"""Cuando no está claro si PayPal cobró, o cuando la tienda y quien compra deciden a la vez."""

from collections.abc import Callable
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.catalogo.modelos import Producto
from app.nucleo.reloj import ahora
from app.pagos.modelos import Pago
from app.pedidos.liberador import liberar_vencidas
from app.pedidos.modelos import Pedido

from .datos import Mensaje, Persona, comprar, quedan
from .paypal_falso import PayPalFalso
from .test_pago import capturar, por_pagar
from .test_reservas import vencer


def cambiar(admin: Persona, codigo: str, estado: str):
    return admin.navegador.put(f"/admin/pedidos/{codigo}/estado", json={"estado": estado})


def pagos(db: Session) -> list[tuple[str, str, str]]:
    db.rollback()
    return [(p.metodo, p.estado, str(p.monto)) for p in db.scalars(select(Pago).order_by(Pago.id_pago))]


@pytest.fixture
def cobrado_sin_apuntar(cliente: TestClient, galleta: Producto, paypal: PayPalFalso) -> str:
    """PayPal cobró, pero su respuesta se perdió."""
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.cortar_tras_cobrar = True
    assert capturar(cliente, codigo).status_code == 503
    return codigo


def test_si_la_tienda_cancela_lo_que_paypal_cobro_queda_por_devolver(
    cobrado_sin_apuntar: str, admin: Persona, db: Session
) -> None:
    pedido = cambiar(admin, cobrado_sin_apuntar, "cancelado").json()
    assert (pedido["estado"], pedido["por_devolver"]) == ("cancelado", True)
    assert pagos(db) == [("paypal", "cobrado", "3.50")]
    assert admin.navegador.get("/admin/tablero").json()["por_devolver"] == 1


def test_si_la_tienda_confirma_lo_que_paypal_cobro_no_se_cobra_al_entregar(
    cobrado_sin_apuntar: str, admin: Persona, db: Session, buzon: list[Mensaje]
) -> None:
    pedido = cambiar(admin, cobrado_sin_apuntar, "confirmado").json()
    assert (pedido["pagado"], pedido["metodo_pago"]) == (True, "paypal")
    assert "al recibirlo" not in "".join(buzon[-1].parrafos)
    for estado in ("listo", "entregado"):
        cambiar(admin, cobrado_sin_apuntar, estado)
    assert pagos(db) == [("paypal", "cobrado", "3.50")]


def test_lo_que_la_tienda_confirma_sin_cobrar_se_paga_al_recibirlo(
    cliente: TestClient, admin: Persona, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    for estado in ("confirmado", "listo", "entregado"):
        assert cambiar(admin, codigo, estado).json()["metodo_pago"] == "efectivo"
    assert pagos(db) == [("paypal", "anulado", "3.50"), ("efectivo", "cobrado", "3.50")]


def test_sin_respuesta_de_paypal_la_tienda_no_decide_a_ciegas(
    cliente: TestClient, admin: Persona, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.caido = True
    for estado in ("cancelado", "confirmado"):
        assert cambiar(admin, codigo, estado).status_code == 503
    assert cliente.get(f"/pedidos/{codigo}").json()["estado"] == "pendiente"


@pytest.mark.parametrize("quien", ["cliente", "tienda", "liberador"])
def test_una_captura_en_vuelo_no_se_da_por_perdida(
    cliente: TestClient, admin: Persona, galleta: Producto, db: Session, paypal: PayPalFalso, quien: str
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.cobra_tarde = True
    assert capturar(cliente, codigo).status_code == 503
    vencer(db, codigo)
    cancelar: dict[str, Callable[[], object]] = {
        "cliente": lambda: cliente.post(f"/pedidos/{codigo}/cancelar"),
        "tienda": lambda: cambiar(admin, codigo, "cancelado"),
        "liberador": lambda: liberar_vencidas(db),
    }
    cancelar[quien]()
    assert cliente.get(f"/pedidos/{codigo}").json()["estado"] == "pendiente"

    paypal.cobrar(next(iter(paypal.ordenes.values())))
    vencer(db, codigo)
    liberar_vencidas(db)
    pedido = cliente.get(f"/pedidos/{codigo}").json()
    assert (pedido["estado"], pedido["pagado"]) == ("confirmado", True)


def test_una_captura_sin_respuesta_que_nunca_llego_se_suelta_mas_tarde(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.cobra_tarde = True
    capturar(cliente, codigo)
    db.execute(update(Pago).values(sin_respuesta=ahora() - timedelta(minutes=11)))
    vencer(db, codigo)
    liberar_vencidas(db)
    assert (cliente.get(f"/pedidos/{codigo}").json()["estado"], quedan(db, galleta)) == ("cancelado", 5)


def test_un_cobro_que_aparece_despues_tambien_se_avisa(
    cobrado_sin_apuntar: str, db: Session, buzon: list[Mensaje]
) -> None:
    vencer(db, cobrado_sin_apuntar)
    liberar_vencidas(db)
    assert [mensaje.asunto.split(" (")[0] for mensaje in buzon] == ["Hemos recibido tu pedido"]


def test_si_paypal_no_contesta_nunca_lo_mira_la_tienda(
    cliente: TestClient, admin: Persona, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 2))
    paypal.caido = True
    vencer(db, codigo)
    liberar_vencidas(db)
    assert cliente.get(f"/pedidos/{codigo}").json()["reserva_expira"] is not None
    vencer(db, codigo, hace=timedelta(hours=7))
    liberar_vencidas(db)
    assert admin.navegador.get("/admin/tablero").json()["por_revisar"] == 1
    assert cambiar(admin, codigo, "cancelado").json()["por_devolver"] is True
    assert quedan(db, galleta) == 5


def test_una_respuesta_rara_de_un_pedido_no_frena_a_los_demas(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    raro, normal = (por_pagar(cliente, (galleta, 1)) for _ in range(2))
    paypal.captura_sin_importe = True
    assert capturar(cliente, raro).status_code == 503
    vencer(db, raro, hace=timedelta(minutes=40))
    vencer(db, normal)
    liberar_vencidas(db)
    assert cliente.get(f"/pedidos/{normal}").json()["estado"] == "cancelado"
    assert cliente.get(f"/pedidos/{raro}").json()["estado"] == "pendiente"


def test_un_fallo_inesperado_con_un_pedido_no_frena_a_los_demas(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.pedidos import estados

    roto, normal = (por_pagar(cliente, (galleta, 1)) for _ in range(2))
    vencer(db, roto)
    vencer(db, normal)
    cancelar = estados.cancelar

    def fallar(db: Session, pedido: Pedido, *args: object, **datos: object) -> None:
        if pedido.codigo == roto:
            raise RuntimeError("inesperado")
        cancelar(db, pedido, *args, **datos)  # type: ignore[arg-type]

    monkeypatch.setattr(estados, "cancelar", fallar)
    liberar_vencidas(db)
    assert cliente.get(f"/pedidos/{normal}").json()["estado"] == "cancelado"


def test_una_orden_que_paypal_cerro_sin_cobrar_se_cambia_por_otra(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.estado_de_captura = "DECLINED"
    rechazo = capturar(cliente, codigo)
    assert (rechazo.status_code, rechazo.json()["motivo"]) == (402, "otra_orden")
    paypal.estado_de_captura = "COMPLETED"
    assert cliente.post(f"/pedidos/{codigo}/paypal").json()["orden"] == "ORDEN2"
    assert capturar(cliente, codigo).json()["pagado"] is True


def test_un_token_revocado_se_renueva(cliente: TestClient, galleta: Producto, paypal: PayPalFalso) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.token_valido = "otro"
    assert capturar(cliente, codigo).json()["pagado"] is True
    assert paypal.tokens == 2


def test_se_guarda_lo_que_paypal_cobro_de_verdad(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    paypal.cobra_otra_cosa = {"value": "0.01"}
    capturar(cliente, por_pagar(cliente, (galleta, 1)))
    assert pagos(db) == [("paypal", "en_revision", "0.01")]


def test_cancelar_otra_vez_no_repite_el_correo(
    cliente: TestClient, galleta: Producto, buzon: list[Mensaje]
) -> None:
    codigo = comprar(cliente, (galleta, 1), nombre="Has ganado un premio en malo.example")["codigo"]
    for _ in range(5):
        assert cliente.post(f"/pedidos/{codigo}/cancelar").status_code == 200
    assert len(buzon) == 2
    assert not any("premio" in parrafo for mensaje in buzon for parrafo in mensaje.parrafos)


def test_deshacer_un_paso_no_repite_el_correo(
    cliente: TestClient, admin: Persona, galleta: Producto, buzon: list[Mensaje]
) -> None:
    codigo = comprar(cliente, (galleta, 1))["codigo"]
    for estado in ("en_preparacion", "confirmado"):
        cambiar(admin, codigo, estado)
    assert len(buzon) == 1
