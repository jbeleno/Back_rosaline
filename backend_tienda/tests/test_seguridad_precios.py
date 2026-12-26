import io
import json
import urllib.request

import pytest
from pydantic import SecretStr

from app import modelos
from app.clientes import servicio as clientes
from app.clientes.esquemas import ClienteCreate
from app.nucleo.ajustes import ajustes
from tests.conftest import cabeceras, crear_cuenta


@pytest.fixture
def compra(client, db_session, producto_test):
    usuario = crear_cuenta(db_session, "ana@example.com")
    cliente = clientes.crear(
        db_session,
        ClienteCreate(
            id_usuario=usuario.id_usuario, nombre="Ana", apellido="Prueba", direccion="Calle 1 # 2-3"
        ),
    )
    crear_cuenta(db_session, "admin@example.com", "admin")
    return {
        "cliente": cliente.id_cliente,
        "producto": producto_test.id_producto,
        "precio": float(producto_test.precio),
        "yo": cabeceras(client, "ana@example.com"),
        "admin": cabeceras(client, "admin@example.com"),
    }


def pedir(client, compra, cantidad=2, **extra):
    pedido = client.post(
        "/pedidos/",
        json={"id_cliente": compra["cliente"], "direccion_envio": "Calle 1 # 2-3", **extra},
        headers=compra["yo"],
    ).json()
    detalle = client.post(
        "/detalle_pedidos/",
        json={
            "id_pedido": pedido["id_pedido"],
            "id_producto": compra["producto"],
            "cantidad": cantidad,
            "precio_unitario": 0.01,
        },
        headers=compra["yo"],
    ).json()
    return pedido, detalle


def pagar(client, compra, pedido, orden="ORDEN-1"):
    return client.post(
        f"/pedidos/{pedido['id_pedido']}/pago", json={"paypal_order_id": orden}, headers=compra["yo"]
    )


def estado(db_session, pedido):
    db_session.expire_all()
    return db_session.get(modelos.Pedido, pedido["id_pedido"]).estado


def test_el_precio_del_pedido_sale_de_la_base(client, compra):
    _, detalle = pedir(client, compra)

    assert detalle["precio_unitario"] == compra["precio"]
    assert detalle["subtotal"] == pytest.approx(2 * compra["precio"])


def test_editar_una_linea_de_pedido_no_cambia_el_precio(client, compra):
    pedido, detalle = pedir(client, compra)

    editado = client.put(
        f"/detalle_pedidos/{detalle['id_detalle']}",
        json={
            "id_pedido": pedido["id_pedido"],
            "id_producto": compra["producto"],
            "cantidad": 3,
            "precio_unitario": 0.01,
        },
        headers=compra["yo"],
    ).json()

    assert editado["subtotal"] == pytest.approx(3 * compra["precio"])


def test_el_precio_del_carrito_sale_de_la_base(client, db_session, compra):
    carrito = client.post("/carritos/", json={"id_cliente": compra["cliente"]}, headers=compra["yo"]).json()
    linea = {
        "id_carrito": carrito["id_carrito"],
        "id_producto": compra["producto"],
        "cantidad": 1,
        "precio_unitario": 0.01,
        "subtotal": 0.01,
    }
    creada = client.post("/detalle_carrito/", json=linea, headers=compra["yo"]).json()
    editada = client.put(
        f"/detalle_carrito/{creada['id_detalle_carrito']}",
        json={**linea, "cantidad": 2},
        headers=compra["yo"],
    ).json()

    assert creada["subtotal"] == compra["precio"]
    assert editada["subtotal"] == pytest.approx(2 * compra["precio"])
    db_session.expire_all()
    guardada = db_session.query(modelos.DetalleCarrito).one()
    assert float(guardada.precio_unitario) == compra["precio"]


def test_un_carrito_abierto_muestra_el_precio_de_hoy(client, db_session, compra):
    carrito = client.post("/carritos/", json={"id_cliente": compra["cliente"]}, headers=compra["yo"]).json()
    client.post(
        "/detalle_carrito/",
        json={
            "id_carrito": carrito["id_carrito"],
            "id_producto": compra["producto"],
            "cantidad": 2,
        },
        headers=compra["yo"],
    )
    db_session.get(modelos.Producto, compra["producto"]).precio = 10
    db_session.commit()

    linea = client.get("/detalle_carrito/", headers=compra["yo"]).json()[0]

    assert linea["subtotal"] == 20


def test_el_cliente_no_confirma_su_pago(client, db_session, compra):
    pedido, _ = pedir(client, compra, estado="Pago confirmado")
    client.put(
        f"/pedidos/{pedido['id_pedido']}",
        json={
            "id_cliente": compra["cliente"],
            "direccion_envio": "Calle 1 # 2-3",
            "estado": "Pago confirmado",
        },
        headers=compra["yo"],
    )

    assert estado(db_session, pedido) == "pendiente"


@pytest.mark.parametrize("metodo", ["post", "put", "delete"])
def test_un_pedido_pagado_no_admite_cambios_del_cliente(client, db_session, compra, metodo):
    pedido, detalle = pedir(client, compra)
    db_session.get(modelos.Pedido, pedido["id_pedido"]).estado = "Pago confirmado"
    db_session.commit()
    linea = {
        "id_pedido": pedido["id_pedido"],
        "id_producto": compra["producto"],
        "cantidad": 9,
        "precio_unitario": 1,
    }
    url = "/detalle_pedidos/" if metodo == "post" else f"/detalle_pedidos/{detalle['id_detalle']}"

    response = client.request(metodo, url, json=None if metodo == "delete" else linea, headers=compra["yo"])

    assert response.status_code == 403


def test_sin_credenciales_de_paypal_queda_pendiente(client, db_session, compra, monkeypatch):
    monkeypatch.setattr(ajustes(), "paypal_client_id", None)
    pedido, _ = pedir(client, compra)

    response = pagar(client, compra, pedido)

    assert response.status_code == 202
    assert response.json()["verificado"] is False
    assert estado(db_session, pedido) == "pendiente"


@pytest.fixture
def paypal_simulado(monkeypatch):
    monkeypatch.setattr(ajustes(), "paypal_client_id", "cliente-de-prueba")
    monkeypatch.setattr(ajustes(), "paypal_client_secret", SecretStr("secreto-de-prueba"))
    orden = {"status": "COMPLETED", "amount": None, "currency": "USD", "urls": []}

    def urlopen(peticion, timeout):
        orden["urls"].append(peticion.full_url)
        if peticion.full_url.endswith("/v1/oauth2/token"):
            datos = {"access_token": "t"}
        else:
            datos = {
                "status": orden["status"],
                "purchase_units": [
                    {
                        "payments": {
                            "captures": [
                                {
                                    "status": "COMPLETED",
                                    "amount": {"currency_code": orden["currency"], "value": orden["amount"]},
                                }
                            ]
                        }
                    }
                ],
            }
        return io.BytesIO(json.dumps(datos).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return orden


def test_paypal_confirma_un_pago_que_coincide(client, db_session, compra, paypal_simulado):
    pedido, _ = pedir(client, compra)
    paypal_simulado["amount"] = f"{2 * compra['precio']:.2f}"

    response = pagar(client, compra, pedido)

    assert response.status_code == 200
    assert estado(db_session, pedido) == "Pago confirmado"
    assert paypal_simulado["urls"][-1] == "https://api-m.sandbox.paypal.com/v2/checkout/orders/ORDEN-1"


@pytest.mark.parametrize("cambio", [{"amount": "0.01"}, {"currency": "COP"}, {"status": "APPROVED"}])
def test_paypal_rechaza_un_pago_que_no_coincide(client, db_session, compra, paypal_simulado, cambio):
    pedido, _ = pedir(client, compra)
    paypal_simulado["amount"] = f"{2 * compra['precio']:.2f}"
    paypal_simulado.update(cambio)

    assert pagar(client, compra, pedido).status_code == 400
    assert estado(db_session, pedido) == "pendiente"


def test_una_orden_de_paypal_no_paga_dos_pedidos(client, db_session, compra, paypal_simulado):
    primero, _ = pedir(client, compra)
    segundo, _ = pedir(client, compra)
    paypal_simulado["amount"] = f"{2 * compra['precio']:.2f}"
    pagar(client, compra, primero)

    assert pagar(client, compra, segundo).status_code == 409
    assert estado(db_session, segundo) == "pendiente"


def test_nadie_paga_el_pedido_de_otro(client, db_session, compra, paypal_simulado):
    pedido, _ = pedir(client, compra)
    crear_cuenta(db_session, "eva@example.com")

    response = client.post(
        f"/pedidos/{pedido['id_pedido']}/pago",
        json={"paypal_order_id": "ORDEN-1"},
        headers=cabeceras(client, "eva@example.com"),
    )

    assert response.status_code == 403
