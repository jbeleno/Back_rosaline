"""Pagos que la tienda tiene que mirar, y lo que hace la API cuando PayPal ya sabe qué pasó."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.catalogo.modelos import Producto
from app.nucleo.ajustes import ajustes
from app.nucleo.reloj import ahora
from app.pagos.modelos import Pago
from app.pedidos.liberador import liberar_vencidas

from .datos import Persona, compra, comprar, quedan
from .paypal_falso import PayPalFalso
from .test_estados import pasar
from .test_pago import capturar, por_pagar
from .test_reservas import vencer


@pytest.fixture
def en_duda(cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso) -> str:
    """Un pedido que pasó horas con PayPal caído. PayPal ya ha vuelto."""
    codigo = por_pagar(cliente, (galleta, 2))
    vencer(db, codigo, hace=timedelta(hours=7))
    paypal.caido = True
    liberar_vencidas(db)
    paypal.caido = False
    assert cliente.get(f"/pedidos/{codigo}").json()["reserva_expira"] is None
    return codigo


def avisos(admin: Persona) -> tuple[int, int]:
    tablero = admin.navegador.get("/admin/tablero").json()
    return tablero["por_revisar"], tablero["por_devolver"]


@pytest.mark.parametrize("olvidada", [False, True])
def test_no_se_da_por_pagado_lo_que_paypal_dice_que_no_cobro(
    admin: Persona, cliente: TestClient, en_duda: str, paypal: PayPalFalso, olvidada: bool
) -> None:
    if olvidada:
        paypal.ordenes.clear()
    respuesta = pasar(admin, en_duda, "confirmado")
    assert (respuesta.status_code, "no tiene cobrado" in respuesta.json()["detail"]) == (409, True)
    pedido = cliente.get(f"/pedidos/{en_duda}").json()
    assert (pedido["estado"], pedido["reserva_expira"] is not None) == ("pendiente", True)
    assert avisos(admin) == (0, 0)


def test_despues_se_puede_pagar_otra_vez_con_una_orden_nueva(
    admin: Persona, cliente: TestClient, en_duda: str, paypal: PayPalFalso
) -> None:
    pasar(admin, en_duda, "confirmado")
    assert cliente.post(f"/pedidos/{en_duda}/paypal").json()["orden"] == "ORDEN2"
    assert capturar(cliente, en_duda).json()["pagado"] is True


def test_despues_se_puede_aceptar_sin_pagar(admin: Persona, en_duda: str) -> None:
    pasar(admin, en_duda, "confirmado")
    aceptado = pasar(admin, en_duda, "confirmado").json()
    assert (aceptado["estado"], aceptado["pagado"]) == ("confirmado", False)


def test_cancelar_lo_que_paypal_no_cobro_no_deja_nada_por_devolver(
    admin: Persona, en_duda: str, galleta: Producto, db: Session
) -> None:
    pedido = pasar(admin, en_duda, "cancelado").json()
    assert (pedido["estado"], pedido["por_devolver"]) == ("cancelado", False)
    assert quedan(db, galleta) == 5


def test_quien_compro_tambien_lo_puede_cancelar(cliente: TestClient, en_duda: str) -> None:
    pedido = cliente.post(f"/pedidos/{en_duda}/cancelar").json()
    assert (pedido["estado"], pedido["por_devolver"]) == ("cancelado", False)


def test_lo_que_paypal_si_cobro_se_acepta(admin: Persona, en_duda: str, paypal: PayPalFalso) -> None:
    paypal.cobrar(paypal.ordenes["ORDEN1"])
    assert pasar(admin, en_duda, "confirmado").json()["pagado"] is True


def test_si_paypal_no_lo_aclara_decide_la_tienda(
    admin: Persona, en_duda: str, paypal: PayPalFalso, db: Session
) -> None:
    # Con el tiempo PayPal deja de encontrar también las que cobró
    paypal.ordenes.clear()
    db.execute(update(Pago).values(creado=ahora() - timedelta(days=40)))
    db.commit()
    assert pasar(admin, en_duda, "confirmado").json()["pagado"] is True


def test_con_paypal_caido_decide_la_tienda(admin: Persona, en_duda: str, paypal: PayPalFalso) -> None:
    paypal.caido = True
    assert pasar(admin, en_duda, "cancelado").json()["por_devolver"] is True


def test_volver_a_preguntar_no_da_por_bueno_un_importe_que_no_cuadra(
    admin: Persona, cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    paypal.cobra_otra_cosa = {"value": "0.01"}
    codigo = por_pagar(cliente, (galleta, 1))
    capturar(cliente, codigo)
    pedido = cliente.post(f"/pedidos/{codigo}/cancelar").json()
    assert (pedido["estado"], pedido["por_devolver"]) == ("cancelado", True)


def test_los_que_revisa_la_tienda_no_impiden_comprar(
    cliente: TestClient, galleta: Producto, torta: Producto, paypal: PayPalFalso
) -> None:
    paypal.estado_de_captura = "PENDING"
    for _ in range(3):
        capturar(cliente, por_pagar(cliente, (galleta, 1)))
    assert cliente.post("/pedidos", json=compra(cliente, (torta, 1))).status_code == 201


def test_un_no_definitivo_de_paypal_no_es_que_no_responda(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.rechazar, paypal.motivo = True, "TRANSACTION_REFUSED"
    rechazo = capturar(cliente, codigo)
    assert (rechazo.status_code, rechazo.json()["motivo"]) == (402, "otra_orden")
    paypal.rechazar = False
    assert cliente.post(f"/pedidos/{codigo}/paypal").json()["orden"] == "ORDEN2"
    assert capturar(cliente, codigo).json()["pagado"] is True


def test_tras_un_no_definitivo_se_puede_cancelar(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.rechazar, paypal.motivo = True, "COMPLIANCE_VIOLATION"
    capturar(cliente, codigo)
    assert cliente.post(f"/pedidos/{codigo}/cancelar").json()["estado"] == "cancelado"


def test_a_quien_se_le_cobro_no_se_le_dice_que_no(
    admin: Persona, cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.cortar_tras_cobrar = True
    capturar(cliente, codigo)
    assert pasar(admin, codigo, "cancelado").json()["por_devolver"] is True
    detalle = capturar(cliente, codigo).json()["detail"]
    assert ("te lo devolvemos" in detalle, "No se te ha cobrado" in detalle) == (True, False)


def test_un_importe_que_paypal_no_admite_no_rompe_la_pagina(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ajustes(), "moneda", "JPY")
    codigo = comprar(cliente, (galleta, 1), metodo_pago="paypal")["codigo"]
    assert cliente.post(f"/pedidos/{codigo}/paypal").status_code == 503


@pytest.fixture
def cobrado_y_perdido(cliente: TestClient, galleta: Producto, paypal: PayPalFalso) -> str:
    """PayPal cobró, la respuesta no llegó, y ahora no encuentra la orden: otra cuenta, por ejemplo."""
    codigo = por_pagar(cliente, (galleta, 2))
    paypal.cortar_tras_cobrar = True
    assert capturar(cliente, codigo).status_code == 503
    paypal.ordenes.clear()
    return codigo


def test_que_paypal_no_la_encuentre_no_es_que_no_cobrara(
    admin: Persona, cliente: TestClient, cobrado_y_perdido: str, db: Session
) -> None:
    vencer(db, cobrado_y_perdido)
    liberar_vencidas(db)
    assert cliente.get(f"/pedidos/{cobrado_y_perdido}").json()["estado"] == "pendiente"
    # Reintentarlo tampoco: no se puede decir que no se ha cobrado
    assert capturar(cliente, cobrado_y_perdido).status_code == 503

    vencer(db, cobrado_y_perdido, hace=timedelta(hours=7))
    db.execute(update(Pago).values(sin_respuesta=ahora() - timedelta(hours=7)))
    db.commit()
    liberar_vencidas(db)
    assert avisos(admin) == (1, 0)
    assert pasar(admin, cobrado_y_perdido, "cancelado").json()["por_devolver"] is True


def test_una_orden_que_caduco_sin_cobrarse_pide_otra(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.ordenes.clear()
    rechazo = capturar(cliente, codigo)
    assert (rechazo.status_code, rechazo.json()["motivo"]) == (402, "otra_orden")
    assert cliente.post(f"/pedidos/{codigo}/paypal").status_code == 200
    assert capturar(cliente, codigo).json()["pagado"] is True


def test_un_no_de_paypal_a_algo_que_ya_cobro_es_que_si(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.cortar_tras_cobrar = True
    capturar(cliente, codigo)
    paypal.motivo_de_repetida = "UN_MOTIVO_NUEVO"
    assert capturar(cliente, codigo).json()["pagado"] is True


@pytest.mark.parametrize(("estado", "con_dinero"), [("PARTIALLY_REFUNDED", True), ("REFUNDED", False)])
def test_lo_que_la_tienda_devolvio_en_paypal(
    admin: Persona,
    cliente: TestClient,
    galleta: Producto,
    paypal: PayPalFalso,
    estado: str,
    con_dinero: bool,
) -> None:
    paypal.cobra_otra_cosa = {"value": "0.01"}
    codigo = por_pagar(cliente, (galleta, 1))
    capturar(cliente, codigo)
    paypal.dejar_captura_en(estado)
    assert pasar(admin, codigo, "confirmado").status_code == (200 if con_dinero else 409)
    assert pasar(admin, codigo, "cancelado").json()["por_devolver"] is con_dinero


def test_un_pago_retenido_que_paypal_deja_de_encontrar_sigue_por_devolver(
    admin: Persona, cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    paypal.estado_de_captura = "PENDING"
    codigo = por_pagar(cliente, (galleta, 1))
    capturar(cliente, codigo)
    paypal.ordenes.clear()
    assert pasar(admin, codigo, "cancelado").json()["por_devolver"] is True
