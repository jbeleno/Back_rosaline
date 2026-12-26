import re

import pytest

from app import modelos
from app.carritos import servicio as carritos
from app.carritos.esquemas import CarritoCreate
from app.clientes import servicio as clientes
from app.clientes.esquemas import ClienteCreate
from app.main import app
from app.nucleo.reloj import ahora
from tests.conftest import cabeceras, crear_cuenta

PUBLICAS = {
    ("get", "/"),
    ("get", "/health"),
    ("get", "/categorias/"),
    ("get", "/categorias/{categoria_id}"),
    ("get", "/categorias/{categoria_id}/productos"),
    ("get", "/productos/"),
    ("get", "/productos/{producto_id}"),
    ("post", "/login"),
    ("post", "/usuarios/"),
    ("post", "/usuarios/confirmar-cuenta"),
    ("post", "/usuarios/reenviar-confirmacion"),
    ("post", "/usuarios/solicitar-recuperacion"),
    ("post", "/usuarios/validar-pin"),
    ("post", "/usuarios/cambiar-contraseña"),
}
SOLO_ADMIN = [
    ("get", "/clientes/"),
    ("delete", "/clientes/1"),
    ("post", "/categorias/"),
    ("put", "/categorias/1"),
    ("delete", "/categorias/1"),
    ("post", "/productos/"),
    ("put", "/productos/1"),
    ("delete", "/productos/1"),
    ("delete", "/pedidos/1"),
    ("get", "/carritos/"),
    ("get", "/usuarios/"),
    ("get", "/usuarios/1"),
    ("put", "/usuarios/1"),
    ("delete", "/usuarios/1"),
    ("get", "/audit/"),
    ("get", "/audit/usuarios/1"),
]
CUERPOS = {
    "/categorias/": {"nombre": "n", "descripcion_corta": "d"},
    "/categorias/1": {"nombre": "n", "descripcion_corta": "d"},
    "/productos/": {"id_categoria": 1, "nombre": "n", "descripcion": "d", "cantidad": 1, "precio": 1},
    "/productos/1": {"id_categoria": 1, "nombre": "n", "descripcion": "d", "cantidad": 1, "precio": 1},
    "/usuarios/1": {},
}


def test_toda_ruta_no_publica_exige_sesion(client):
    for ruta, operaciones in app.openapi()["paths"].items():
        for metodo in operaciones:
            if (metodo, ruta) not in PUBLICAS:
                url = re.sub(r"\{[^}]+\}", "1", ruta)
                response = client.request(metodo, url, json={})
                assert response.status_code == 401, f"{metodo} {ruta}"


@pytest.mark.parametrize(("metodo", "url"), SOLO_ADMIN)
def test_un_cliente_no_usa_rutas_de_administracion(client, db_session, metodo, url):
    crear_cuenta(db_session, "cliente@example.com")

    response = client.request(
        metodo, url, json=CUERPOS.get(url), headers=cabeceras(client, "cliente@example.com")
    )

    assert response.status_code == 403


@pytest.fixture
def dos_clientes(db_session, producto_test):
    datos = {}
    for nombre in ("ana", "eva"):
        usuario = crear_cuenta(db_session, f"{nombre}@example.com")
        cliente = clientes.crear(
            db_session,
            ClienteCreate(
                id_usuario=usuario.id_usuario, nombre=nombre, apellido="Prueba", direccion="Calle 1 # 2-3"
            ),
        )
        carrito = carritos.crear(db_session, CarritoCreate(id_cliente=cliente.id_cliente))
        pedido = modelos.Pedido(
            id_cliente=cliente.id_cliente, direccion_envio="Calle 1 # 2-3", fecha_pedido=ahora()
        )
        db_session.add(pedido)
        db_session.flush()
        linea_carrito = modelos.DetalleCarrito(
            id_carrito=carrito.id_carrito,
            id_producto=producto_test.id_producto,
            cantidad=1,
            precio_unitario=1,
            subtotal=1,
        )
        linea_pedido = modelos.DetallePedido(
            id_pedido=pedido.id_pedido,
            id_producto=producto_test.id_producto,
            cantidad=1,
            precio_unitario=1,
            subtotal=1,
        )
        db_session.add_all([linea_carrito, linea_pedido])
        db_session.commit()
        datos[nombre] = {
            "usuario": usuario.id_usuario,
            "cliente": cliente.id_cliente,
            "carrito": carrito.id_carrito,
            "pedido": pedido.id_pedido,
            "linea_carrito": linea_carrito.id_detalle_carrito,
            "linea_pedido": linea_pedido.id_detalle,
            "producto": producto_test.id_producto,
        }
    return datos


def cuerpo(tipo, ids):
    return {
        "cliente": {"id_usuario": ids["usuario"], "nombre": "x", "apellido": "y"},
        "pedido": {"id_cliente": ids["cliente"], "direccion_envio": "Otra calle 123"},
        "carrito": {"id_cliente": ids["cliente"]},
        "linea_carrito": {
            "id_carrito": ids["carrito"],
            "id_producto": ids["producto"],
            "cantidad": 1,
            "precio_unitario": 1,
            "subtotal": 1,
        },
        "linea_pedido": {
            "id_pedido": ids["pedido"],
            "id_producto": ids["producto"],
            "cantidad": 1,
            "precio_unitario": 1,
        },
        None: None,
    }[tipo]


AJENAS = [
    ("get", "/clientes/{cliente}", None),
    ("get", "/clientes/usuario/{usuario}", None),
    ("put", "/clientes/{cliente}", "cliente"),
    ("post", "/clientes/", "cliente"),
    ("get", "/clientes/{cliente}/pedidos", None),
    ("get", "/clientes/{cliente}/carritos", None),
    ("post", "/pedidos/", "pedido"),
    ("get", "/pedidos/{pedido}", None),
    ("put", "/pedidos/{pedido}", "pedido"),
    ("get", "/pedidos/{pedido}/productos", None),
    ("post", "/detalle_pedidos/", "linea_pedido"),
    ("get", "/detalle_pedidos/?pedido_id={pedido}", None),
    ("put", "/detalle_pedidos/{linea_pedido}", "linea_pedido"),
    ("delete", "/detalle_pedidos/{linea_pedido}", None),
    ("post", "/carritos/", "carrito"),
    ("put", "/carritos/{carrito}", "carrito"),
    ("delete", "/carritos/{carrito}", None),
    ("get", "/carritos/{carrito}/productos", None),
    ("post", "/detalle_carrito/", "linea_carrito"),
    ("get", "/detalle_carrito/?carrito_id={carrito}", None),
    ("put", "/detalle_carrito/{linea_carrito}", "linea_carrito"),
    ("delete", "/detalle_carrito/{linea_carrito}", None),
]


@pytest.mark.parametrize(("metodo", "url", "tipo"), AJENAS)
def test_un_cliente_no_ve_ni_cambia_lo_ajeno(client, dos_clientes, metodo, url, tipo):
    eva = dos_clientes["eva"]

    response = client.request(
        metodo, url.format(**eva), json=cuerpo(tipo, eva), headers=cabeceras(client, "ana@example.com")
    )

    assert response.status_code == 403, response.text


@pytest.mark.parametrize(
    ("recurso", "tipo"),
    [
        ("clientes", "cliente"),
        ("pedidos", "pedido"),
        ("carritos", "carrito"),
        ("detalle_carrito", "linea_carrito"),
        ("detalle_pedidos", "linea_pedido"),
    ],
)
def test_un_cliente_no_mueve_lo_suyo_a_otra_cuenta(client, db_session, dos_clientes, recurso, tipo):
    propio = dos_clientes["ana"][tipo]
    destino = dos_clientes["eva"]
    if tipo == "cliente":
        otra = crear_cuenta(db_session, "sin-perfil@example.com")
        destino = {**destino, "usuario": otra.id_usuario}

    response = client.put(
        f"/{recurso}/{propio}", json=cuerpo(tipo, destino), headers=cabeceras(client, "ana@example.com")
    )

    assert response.status_code == 403, response.text


@pytest.mark.parametrize(
    "url", ["/pedidos/", "/detalle_pedidos/", "/detalle_carrito/", "/pedidos/estado/pendiente"]
)
def test_los_listados_solo_traen_lo_propio(client, dos_clientes, url):
    response = client.get(url, headers=cabeceras(client, "ana@example.com"))

    assert response.status_code == 200
    assert len(response.json()) == 1
