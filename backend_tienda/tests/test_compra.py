"""Hacer un pedido: qué se comprueba, qué se reserva y qué queda congelado."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.catalogo.modelos import Categoria, Producto
from app.nucleo.ajustes import ajustes
from app.pedidos.modelos import Pedido

from .datos import Mensaje, Persona, compra, comprar, producto, quedan
from .paypal_falso import PayPalFalso


def test_comprar_sin_cuenta_y_seguir_el_pedido(
    cliente: TestClient, galleta: Producto, db: Session, buzon: list[Mensaje]
) -> None:
    pedido = comprar(cliente, (galleta, 2), nota="Sin nueces")
    assert (pedido["estado"], pedido["total"], pedido["pagado"]) == ("confirmado", 7.0, False)
    assert pedido["contacto"]["nota"] == "Sin nueces"
    assert quedan(db, galleta) == 3
    assert (buzon[0].para, pedido["codigo"] in buzon[0].asunto) == ("laura@ejemplo.com", True)

    visto = cliente.get(f"/pedidos/{pedido['codigo'].lower()}").json()
    assert [paso["estado"] for paso in visto["historial"]] == ["confirmado"]
    assert visto["contacto"] is None


def test_un_pedido_sin_cuenta_aparece_al_entrar_con_ese_correo(
    cliente: TestClient, laura: Persona, otra: Persona, galleta: Producto
) -> None:
    codigo = comprar(cliente, (galleta, 1), correo="LAURA@ejemplo.com")["codigo"]
    comprar(laura.navegador, (galleta, 1))
    assert laura.navegador.get("/pedidos").json()["total"] == 2
    assert otra.navegador.get("/pedidos").json()["total"] == 0
    assert laura.navegador.get(f"/pedidos/{codigo}").json()["contacto"]["nombre"] == "Laura Prueba"
    assert otra.navegador.get(f"/pedidos/{codigo}").json()["contacto"] is None


def test_un_codigo_que_no_existe_es_un_404(cliente: TestClient) -> None:
    assert cliente.get("/pedidos/NOEXISTE").status_code == 404


def test_el_precio_y_el_nombre_quedan_congelados(
    laura: Persona, admin: Persona, galleta: Producto, db: Session
) -> None:
    codigo = comprar(laura.navegador, (galleta, 2))["codigo"]
    galleta.precio, galleta.nombre = Decimal("9.99"), "Otra cosa"
    db.commit()
    linea = laura.navegador.get(f"/pedidos/{codigo}").json()["lineas"][0]
    assert (linea["nombre"], linea["precio_unitario"], linea["subtotal"]) == ("Oreo", 3.5, 7.0)


def test_si_el_precio_cambio_no_se_crea_el_pedido(
    cliente: TestClient, galleta: Producto, db: Session
) -> None:
    respuesta = cliente.post("/pedidos", json=compra(cliente, (galleta, 1), total_esperado="1.00"))
    assert (respuesta.status_code, respuesta.json()["motivo"]) == (409, "precio")
    assert quedan(db, galleta) == 5


def test_si_no_hay_bastantes_dice_cuantas_quedan(
    cliente: TestClient, galleta: Producto, torta: Producto, db: Session
) -> None:
    respuesta = cliente.post("/pedidos", json=compra(cliente, (galleta, 6), (torta, 1)))
    assert respuesta.status_code == 409
    assert respuesta.json()["motivo"] == "existencias"
    assert respuesta.json()["problemas"] == [{"id_producto": galleta.id_producto, "quedan": 5}]
    assert db.scalar(select(func.count()).select_from(Pedido)) == 0


def test_un_producto_retirado_no_se_vende(cliente: TestClient, galleta: Producto, db: Session) -> None:
    cuerpo = compra(cliente, (galleta, 1))
    galleta.activo = False
    db.commit()
    respuesta = cliente.post("/pedidos", json=cuerpo)
    assert respuesta.json()["problemas"] == [{"id_producto": galleta.id_producto, "quedan": 0}]


def test_lo_que_va_por_encargo_no_gasta_existencias_ni_las_devuelve(
    laura: Persona, torta: Producto, db: Session
) -> None:
    pedido = comprar(laura.navegador, (torta, 3))
    assert quedan(db, torta) == 0
    cancelado = laura.navegador.post(f"/pedidos/{pedido['codigo']}/cancelar")
    assert cancelado.json()["estado"] == "cancelado"
    assert quedan(db, torta) == 0


def test_repetir_el_envio_devuelve_el_mismo_pedido(
    cliente: TestClient, galleta: Producto, db: Session, buzon: list[Mensaje]
) -> None:
    cuerpo = compra(cliente, (galleta, 1))
    primero, segundo = (cliente.post("/pedidos", json=cuerpo).json()["codigo"] for _ in range(2))
    assert primero == segundo
    assert quedan(db, galleta) == 4
    assert len(buzon) == 1


def test_el_domicilio_pide_direccion_y_suma_su_coste(cliente: TestClient, galleta: Producto) -> None:
    sin_direccion = compra(cliente, (galleta, 1), modalidad="domicilio")
    assert cliente.post("/pedidos", json=sin_direccion).status_code == 422
    pedido = comprar(cliente, (galleta, 1), modalidad="domicilio", direccion="Calle 1 # 2-3")
    assert (pedido["subtotal"], pedido["costo_envio"], pedido["total"]) == (3.5, 2.5, 6.0)


def test_recoger_no_guarda_la_direccion(cliente: TestClient, galleta: Producto) -> None:
    pedido = comprar(cliente, (galleta, 1), direccion="Calle 1 # 2-3")
    assert (pedido["contacto"]["direccion"], pedido["costo_envio"]) == (None, 0)


@pytest.mark.parametrize(
    "cambios",
    [
        {"lineas": []},
        {"lineas": [{"id_producto": 1, "cantidad": 0}]},
        {"lineas": [{"id_producto": 1, "cantidad": 1}, {"id_producto": 1, "cantidad": 1}]},
        {"correo": "no es un correo"},
        {"telefono": "abc"},
        {"nombre": " "},
        {"clave": "no es un uuid"},
        {"metodo_pago": "bitcoin"},
        {"total_esperado": "Infinity"},
    ],
)
def test_pedidos_que_no_valen(cliente: TestClient, galleta: Producto, cambios: dict[str, object]) -> None:
    assert cliente.post("/pedidos", json=compra(cliente, (galleta, 1), **cambios)).status_code == 422


def test_no_se_acumulan_pedidos_sin_pagar(cliente: TestClient, galleta: Producto) -> None:
    for _ in range(3):
        comprar(cliente, (galleta, 1))
    cuarto = cliente.post("/pedidos", json=compra(cliente, (galleta, 1)))
    assert (cuarto.status_code, "3 pedidos" in cuarto.json()["detail"]) == (400, True)


def test_los_que_esperan_a_paypal_tambien_cuentan(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    for _ in range(3):
        comprar(cliente, (galleta, 1), metodo_pago="paypal")
    assert cliente.post("/pedidos", json=compra(cliente, (galleta, 1))).status_code == 400


def test_quien_usa_un_correo_ajeno_ni_le_gasta_los_pedidos_ni_sabe_si_los_tiene(
    cliente: TestClient, laura: Persona, db: Session, categoria: Categoria
) -> None:
    brownie = producto(db, categoria, "Brownie", "3.00", existencias=9)
    for navegador in (laura.navegador, cliente):
        for _ in range(3):
            comprar(navegador, (brownie, 1), correo=laura.correo)
        assert navegador.post("/pedidos", json=compra(navegador, (brownie, 1), correo=laura.correo)).is_error


def test_quien_no_tiene_ficha_de_cliente_tambien_ve_su_carrito_vaciarse(
    admin: Persona, galleta: Producto
) -> None:
    admin.navegador.put("/carrito", json=[{"id_producto": galleta.id_producto, "cantidad": 1}])
    comprar(admin.navegador, (galleta, 1))
    assert admin.navegador.get("/carrito").json() == []


def test_comprar_quita_del_carrito_solo_lo_comprado(
    laura: Persona, galleta: Producto, torta: Producto
) -> None:
    lineas = [{"id_producto": producto.id_producto, "cantidad": 1} for producto in (galleta, torta)]
    laura.navegador.put("/carrito", json=lineas)
    comprar(laura.navegador, (galleta, 1))
    assert laura.navegador.get("/carrito").json() == [{"id_producto": torta.id_producto, "cantidad": 1}]


def test_la_tienda_puede_no_admitir_el_pago_al_recibir(
    cliente: TestClient, galleta: Producto, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ajustes(), "pago_al_recibir", False)
    assert cliente.get("/tienda").json()["pago_al_recibir"] is False
    assert cliente.post("/pedidos", json=compra(cliente, (galleta, 1))).status_code == 400


def test_cancelar_devuelve_las_existencias_una_sola_vez(
    cliente: TestClient, galleta: Producto, db: Session, buzon: list[Mensaje]
) -> None:
    ruta = f"/pedidos/{comprar(cliente, (galleta, 2))['codigo']}/cancelar"
    assert cliente.post(ruta).json()["estado"] == "cancelado"
    assert cliente.post(ruta).status_code == 200
    assert quedan(db, galleta) == 5
    assert buzon[-1].asunto.startswith("Tu pedido se ha cancelado")


def test_el_pedido_de_una_cuenta_solo_lo_cancela_ella(
    cliente: TestClient, laura: Persona, otra: Persona, galleta: Producto
) -> None:
    ruta = f"/pedidos/{comprar(laura.navegador, (galleta, 1))['codigo']}/cancelar"
    assert cliente.post(ruta).status_code == 403
    assert otra.navegador.post(ruta).status_code == 403
    assert laura.navegador.post(ruta).status_code == 200


def test_borrar_la_cuenta_conserva_el_pedido(laura: Persona, admin: Persona, galleta: Producto) -> None:
    codigo = comprar(laura.navegador, (galleta, 1))["codigo"]
    admin.navegador.delete(f"/admin/usuarios/{laura.id_usuario}")
    pedido = admin.navegador.get(f"/pedidos/{codigo}").json()
    assert (pedido["total"], pedido["contacto"]["nombre"]) == (3.5, "Laura Prueba")
