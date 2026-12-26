"""Lo que no se paga a tiempo vuelve a la venta."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.catalogo.modelos import Producto
from app.nucleo.reloj import ahora
from app.pedidos.liberador import liberar_vencidas
from app.pedidos.modelos import Pedido

from .datos import comprar, quedan
from .paypal_falso import PayPalFalso
from .test_pago import capturar, por_pagar


def vencer(db: Session, codigo: str, hace: timedelta = timedelta(minutes=31)) -> None:
    db.execute(
        update(Pedido)
        .where(Pedido.codigo == codigo)
        .values(reserva_expira=ahora() - timedelta(seconds=1), fecha_pedido=ahora() - hace)
    )
    db.commit()


def test_una_reserva_vencida_se_cancela_y_devuelve_las_existencias(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    vencido, vigente = (por_pagar(cliente, (galleta, 2)) for _ in range(2))
    vencer(db, vencido)
    assert liberar_vencidas(db) == 1
    assert liberar_vencidas(db) == 0
    assert quedan(db, galleta) == 3
    pedido = cliente.get(f"/pedidos/{vencido}").json()
    assert (pedido["estado"], pedido["historial"][-1]["nota"]) == ("cancelado", "No se pagó a tiempo")
    assert cliente.get(f"/pedidos/{vigente}").json()["estado"] == "pendiente"
    assert "a tiempo" in capturar(cliente, vencido).json()["detail"]


def test_no_libera_un_pedido_que_paypal_cobro_y_no_se_apunto(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 2))
    paypal.cortar_tras_cobrar = True
    capturar(cliente, codigo)
    vencer(db, codigo)
    liberar_vencidas(db)
    pedido = cliente.get(f"/pedidos/{codigo}").json()
    assert (pedido["estado"], pedido["pagado"]) == ("confirmado", True)
    assert quedan(db, galleta) == 3


def test_con_paypal_caido_espera_y_al_final_lo_suelta(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 2))
    paypal.caido = True
    vencer(db, codigo)
    liberar_vencidas(db)
    assert cliente.get(f"/pedidos/{codigo}").json()["estado"] == "pendiente"
    vencer(db, codigo, hace=timedelta(hours=7))
    liberar_vencidas(db)
    assert quedan(db, galleta) == 5


def test_un_pedido_confirmado_no_caduca(cliente: TestClient, galleta: Producto, db: Session) -> None:
    codigo = comprar(cliente, (galleta, 1))["codigo"]
    assert liberar_vencidas(db) == 0
    assert cliente.get(f"/pedidos/{codigo}").json()["reserva_expira"] is None


def test_si_nunca_llego_a_paypal_se_suelta_sin_preguntar(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = comprar(cliente, (galleta, 1), metodo_pago="paypal")["codigo"]
    paypal.caido = True
    vencer(db, codigo)
    liberar_vencidas(db)
    assert quedan(db, galleta) == 5
    assert paypal.peticiones == []
