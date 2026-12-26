"""Lo que hace la tienda con un pedido, y su tablero del día."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.catalogo.modelos import Producto
from app.nucleo.reloj import hoy_en_la_tienda
from app.pedidos.estados import SIGUIENTES
from app.pedidos.modelos import Pedido

from .datos import Mensaje, Persona, comprar, quedan
from .paypal_falso import PayPalFalso
from .test_pago import capturar, por_pagar


def pasar(admin: Persona, codigo: str, *estados: str):
    for estado in estados:
        respuesta = admin.navegador.put(f"/admin/pedidos/{codigo}/estado", json={"estado": estado})
    return respuesta


def test_de_la_cocina_a_la_puerta(
    admin: Persona, cliente: TestClient, galleta: Producto, buzon: list[Mensaje]
) -> None:
    codigo = comprar(cliente, (galleta, 1), modalidad="domicilio", direccion="Calle 1 # 2-3")["codigo"]
    pedido = pasar(admin, codigo, "en_preparacion", "listo", "en_camino", "entregado").json()
    assert (pedido["estado"], pedido["pagado"], pedido["por_devolver"]) == ("entregado", True, False)
    assert [paso["estado"] for paso in pedido["historial"]][-2:] == ["en_camino", "entregado"]
    assert [m.asunto.split(" (")[0] for m in buzon] == ["Hemos recibido tu pedido", "Tu pedido va en camino"]


def test_recoger_avisa_cuando_esta_listo_y_no_sale_a_repartir(
    admin: Persona, cliente: TestClient, galleta: Producto, buzon: list[Mensaje]
) -> None:
    codigo = comprar(cliente, (galleta, 1))["codigo"]
    assert pasar(admin, codigo, "listo").status_code == 200
    assert buzon[-1].asunto.startswith("Tu pedido está listo")
    respuesta = pasar(admin, codigo, "en_camino")
    assert (respuesta.status_code, "«listo» no puede pasar a «en camino»" in respuesta.json()["detail"]) == (
        409,
        True,
    )


@pytest.mark.parametrize("final", ["entregado", "cancelado"])
def test_un_pedido_cerrado_no_cambia(
    admin: Persona, cliente: TestClient, galleta: Producto, final: str
) -> None:
    codigo = comprar(cliente, (galleta, 1))["codigo"]
    pasar(admin, codigo, "listo", final)
    for estado in SIGUIENTES:
        assert pasar(admin, codigo, estado).status_code == 409


def test_cancelar_desde_la_tienda_devuelve_existencias_y_señala_lo_cobrado(
    admin: Persona, cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 2))
    capturar(cliente, codigo)
    pedido = pasar(admin, codigo, "cancelado").json()
    assert (pedido["estado"], pedido["por_devolver"]) == ("cancelado", True)
    assert quedan(db, galleta) == 5

    def avisos() -> tuple[int, int]:
        listado = admin.navegador.get("/admin/pedidos", params={"atencion": "por_devolver"}).json()
        return listado["total"], admin.navegador.get("/admin/tablero").json()["por_devolver"]

    assert avisos() == (1, 1)
    ruta = f"/admin/pedidos/{codigo}/devolucion"
    assert admin.navegador.post(ruta).json()["por_devolver"] is False
    assert avisos() == (0, 0)
    assert admin.navegador.post(ruta).status_code == 409


def test_los_atrasados_se_cuentan_y_se_listan_igual(
    admin: Persona, cliente: TestClient, galleta: Producto, db: Session
) -> None:
    ayer = hoy_en_la_tienda() - timedelta(days=1)
    atrasado, entregado, _ = (comprar(cliente, (galleta, 1))["codigo"] for _ in range(3))
    for codigo in (atrasado, entregado):
        db.execute(update(Pedido).where(Pedido.codigo == codigo).values(entrega_fecha=ayer))
    db.commit()
    pasar(admin, entregado, "listo", "entregado")
    listado = admin.navegador.get("/admin/pedidos", params={"atencion": "atrasados"}).json()
    assert [pedido["codigo"] for pedido in listado["datos"]] == [atrasado]
    assert admin.navegador.get("/admin/tablero").json()["atrasados"] == 1


def test_tablero_del_dia(admin: Persona, cliente: TestClient, galleta: Producto, torta: Producto) -> None:
    primero = comprar(cliente, (galleta, 2), (torta, 1))
    fecha = primero["entrega_fecha"]
    segundo = comprar(cliente, (galleta, 1), entrega_fecha=fecha)
    cancelado = comprar(cliente, (galleta, 1), entrega_fecha=fecha)
    cliente.post(f"/pedidos/{cancelado['codigo']}/cancelar")
    pasar(admin, segundo["codigo"], "listo")

    tablero = admin.navegador.get("/admin/tablero", params={"fecha": fecha}).json()
    assert [p["codigo"] for p in tablero["pedidos"]] == [primero["codigo"], segundo["codigo"]]
    hornear = {p["nombre"]: (p["cantidad"], p["faltan"]) for p in tablero["hornear"]}
    assert list(hornear.items()) == [("Oreo", (3, 2)), ("Torta de cumpleaños", (1, 1))]
    assert (tablero["por_cobrar"], tablero["atrasados"], tablero["cerrado"]) == (40.5, 0, False)

    pasar(admin, primero["codigo"], "listo")
    pasar(admin, segundo["codigo"], "entregado")
    assert admin.navegador.get("/admin/tablero", params={"fecha": fecha}).json()["por_cobrar"] == 37.0


def test_lo_que_falta_por_hornear_va_primero(
    admin: Persona, cliente: TestClient, galleta: Producto, torta: Producto
) -> None:
    pendiente = comprar(cliente, (torta, 1))
    hecho = comprar(cliente, (galleta, 3), entrega_fecha=pendiente["entrega_fecha"])
    pasar(admin, hecho["codigo"], "listo")
    tablero = admin.navegador.get("/admin/tablero", params={"fecha": pendiente["entrega_fecha"]}).json()
    assert [(p["nombre"], p["faltan"]) for p in tablero["hornear"]] == [
        ("Torta de cumpleaños", 1),
        ("Oreo", 0),
    ]


def test_filtrar_y_buscar_pedidos(
    admin: Persona, cliente: TestClient, laura: Persona, galleta: Producto
) -> None:
    uno = comprar(cliente, (galleta, 1), nombre="Ana Ruiz", correo="ana@ejemplo.com", telefono="311 222 3344")
    dos = comprar(laura.navegador, (galleta, 1))
    pasar(admin, dos["codigo"], "listo")

    def codigos(**filtros: str) -> list[str]:
        return [p["codigo"] for p in admin.navegador.get("/admin/pedidos", params=filtros).json()["datos"]]

    assert codigos() == [dos["codigo"], uno["codigo"]]
    assert codigos(estado="listo") == [dos["codigo"]]
    for texto in ("ana r", "ANA@", "311 222", uno["codigo"].lower()):
        assert codigos(buscar=texto) == [uno["codigo"]]
    assert codigos(entrega="2000-01-01") == []
