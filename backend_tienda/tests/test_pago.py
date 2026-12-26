"""Cobrar con PayPal, contra un servidor local que habla su protocolo."""

import logging
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.catalogo.modelos import Producto
from app.nucleo.ajustes import ajustes
from app.pagos import monedas
from app.pagos.servicio import pasarela

from .datos import Mensaje, Persona, compra, comprar, quedan
from .paypal_falso import PayPalFalso


def por_pagar(cliente: TestClient, *lineas: tuple[Producto, int]) -> str:
    """Un pedido con su orden de PayPal abierta."""
    codigo = comprar(cliente, *lineas, metodo_pago="paypal")["codigo"]
    assert cliente.post(f"/pedidos/{codigo}/paypal").status_code == 200
    return codigo


def capturar(cliente: TestClient, codigo: str):
    return cliente.post(f"/pedidos/{codigo}/paypal/captura")


def test_primero_se_reserva_despues_se_cobra(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso, buzon: list[Mensaje]
) -> None:
    pedido = comprar(cliente, (galleta, 2), metodo_pago="paypal")
    assert (pedido["estado"], pedido["reserva_expira"] is not None) == ("pendiente", True)
    assert quedan(db, galleta) == 3
    assert (paypal.ordenes, buzon) == ({}, [])

    orden = cliente.post(f"/pedidos/{pedido['codigo']}/paypal").json()["orden"]
    unidad = paypal.ordenes[orden]["purchase_units"][0]
    assert unidad["amount"] == {"currency_code": "USD", "value": "7.00"}
    assert unidad["reference_id"] == pedido["codigo"]

    cobrado = capturar(cliente, pedido["codigo"]).json()
    assert (cobrado["estado"], cobrado["pagado"], cobrado["reserva_expira"]) == ("confirmado", True, None)
    assert len(buzon) == 1


def test_pedir_la_orden_o_cobrar_dos_veces_no_cobra_dos_veces(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso, buzon: list[Mensaje]
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    cliente.post(f"/pedidos/{codigo}/paypal")
    assert len(paypal.ordenes) == 1
    assert [capturar(cliente, codigo).status_code for _ in range(2)] == [200, 200]
    assert (paypal.capturas_hechas, len(buzon)) == (1, 1)
    assert cliente.post(f"/pedidos/{codigo}/paypal").json()["motivo"] == "pagado"


def test_si_se_corta_justo_despues_de_cobrar_reintentar_lo_recupera(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.cortar_tras_cobrar = True
    assert capturar(cliente, codigo).status_code == 503
    assert cliente.get(f"/pedidos/{codigo}").json()["estado"] == "pendiente"
    assert capturar(cliente, codigo).json()["pagado"] is True
    assert paypal.capturas_hechas == 1


def test_un_pago_rechazado_se_puede_reintentar(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.rechazar = True
    rechazo = capturar(cliente, codigo)
    assert (rechazo.status_code, "no se te ha cobrado" in rechazo.json()["detail"]) == (402, True)
    assert quedan(db, galleta) == 4
    paypal.rechazar = False
    assert capturar(cliente, codigo).json()["estado"] == "confirmado"


@pytest.mark.parametrize(
    ("estado", "cobro"),
    [("PENDING", {}), ("COMPLETED", {"value": "0.01"}), ("COMPLETED", {"currency_code": "MXN"})],
    ids=["retenido", "de menos", "en otra moneda"],
)
def test_un_cobro_dudoso_lo_revisa_la_tienda(
    cliente: TestClient,
    admin: Persona,
    galleta: Producto,
    paypal: PayPalFalso,
    estado: str,
    cobro: dict[str, str],
) -> None:
    paypal.estado_de_captura, paypal.cobra_otra_cosa = estado, cobro
    codigo = por_pagar(cliente, (galleta, 1))
    pedido = capturar(cliente, codigo).json()
    assert (pedido["estado"], pedido["pagado"], pedido["reserva_expira"]) == ("pendiente", False, None)
    assert capturar(cliente, codigo).json()["motivo"] == "en_revision"
    assert admin.navegador.get("/admin/tablero").json()["por_revisar"] == 1
    listado = admin.navegador.get("/admin/pedidos").json()["datos"]
    assert [pedido["por_revisar"] for pedido in listado] == [True]

    ruta = f"/admin/pedidos/{codigo}/estado"
    assert admin.navegador.put(ruta, json={"estado": "confirmado"}).json()["pagado"] is True


def test_cobrar_un_pedido_cancelado_no_cobra(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    assert cliente.post(f"/pedidos/{codigo}/cancelar").json()["estado"] == "cancelado"
    assert (capturar(cliente, codigo).json()["motivo"], paypal.capturas_hechas) == ("cancelado", 0)


def test_no_se_cancela_un_pedido_que_paypal_ya_cobro(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso, buzon: list[Mensaje]
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.cortar_tras_cobrar = True
    capturar(cliente, codigo)
    respuesta = cliente.post(f"/pedidos/{codigo}/cancelar")
    assert (respuesta.json()["estado"], respuesta.json()["pagado"]) == ("confirmado", True)
    assert [mensaje.asunto.split(" (")[0] for mensaje in buzon] == ["Hemos recibido tu pedido"]
    assert quedan(db, galleta) == 4


def test_con_paypal_caido_no_se_pierde_el_pedido(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso, caplog: pytest.LogCaptureFixture
) -> None:
    paypal.caido = True
    codigo = comprar(cliente, (galleta, 1), metodo_pago="paypal")["codigo"]
    with caplog.at_level(logging.ERROR):
        assert cliente.post(f"/pedidos/{codigo}/paypal").status_code == 503
    assert codigo in caplog.text
    paypal.caido = False
    cliente.post(f"/pedidos/{codigo}/paypal")
    paypal.caido = True
    assert cliente.post(f"/pedidos/{codigo}/cancelar").status_code == 503
    assert cliente.get(f"/pedidos/{codigo}").json()["estado"] == "pendiente"


def test_un_pedido_pagado_no_lo_cancela_quien_compro(
    laura: Persona, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(laura.navegador, (galleta, 1))
    capturar(laura.navegador, codigo)
    assert laura.navegador.post(f"/pedidos/{codigo}/cancelar").status_code == 409


def test_en_una_moneda_que_paypal_no_admite_no_se_puede_cobrar(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso, monkeypatch: pytest.MonkeyPatch
) -> None:
    codigo = comprar(cliente, (galleta, 1), metodo_pago="paypal")["codigo"]
    monkeypatch.setattr(ajustes(), "moneda", "COP")
    pasarela.cache_clear()

    tienda = cliente.get("/tienda").json()
    assert (tienda["moneda"], tienda["pago_en_linea"], tienda["paypal_client_id"]) == ("COP", False, None)
    en_pesos = cliente.post("/pedidos", json=compra(cliente, (galleta, 1), metodo_pago="paypal"))
    assert en_pesos.status_code == 400
    assert cliente.post(f"/pedidos/{codigo}/paypal").status_code == 503
    assert paypal.ordenes == {}
    assert comprar(cliente, (galleta, 1))["moneda"] == "COP"


def test_sin_credenciales_no_se_ofrece_paypal(cliente: TestClient, galleta: Producto) -> None:
    assert cliente.get("/tienda").json()["pago_en_linea"] is False
    cuerpo = compra(cliente, (galleta, 1), metodo_pago="paypal")
    assert cliente.post("/pedidos", json=cuerpo).status_code == 400


def test_la_simulacion_recorre_la_compra_entera(
    cliente: TestClient, galleta: Producto, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ajustes(), "paypal_simulado", True)
    pasarela.cache_clear()
    assert cliente.get("/tienda").json()["pago_simulado"] is True
    assert capturar(cliente, por_pagar(cliente, (galleta, 1))).json()["pagado"] is True


def test_capturar_sin_haber_empezado(cliente: TestClient, galleta: Producto, paypal: PayPalFalso) -> None:
    codigo = comprar(cliente, (galleta, 1), metodo_pago="paypal")["codigo"]
    assert capturar(cliente, codigo).status_code == 409


@pytest.mark.parametrize(
    ("monto", "moneda", "esperado"), [("7", "USD", "7.00"), ("7.50", "EUR", "7.50"), ("700.00", "JPY", "700")]
)
def test_el_importe_se_escribe_como_lo_pide_paypal(monto: str, moneda: str, esperado: str) -> None:
    assert monedas.importe(Decimal(monto), moneda) == esperado


@pytest.mark.parametrize(("monto", "moneda"), [("8500", "COP"), ("7.50", "JPY")])
def test_un_importe_que_paypal_no_puede_cobrar(monto: str, moneda: str) -> None:
    with pytest.raises(ValueError, match="PayPal"):
        monedas.importe(Decimal(monto), moneda)
