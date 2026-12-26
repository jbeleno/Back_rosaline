"""Recorre todas las rutas: una nueva sin protección hace fallar estas pruebas."""

import re

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.main import DOMINIOS

from .datos import Persona

RUTAS = [
    (metodo, re.sub(r"\{fecha\}", "2030-01-02", re.sub(r"\{id_\w+\}", "1", ruta.path)))
    for dominio in DOMINIOS
    for ruta in dominio.rutas.routes
    if isinstance(ruta, APIRoute)
    for metodo in ruta.methods
]
ADMINISTRACION = [ruta for ruta in RUTAS if ruta[1].startswith("/admin")]
DE_CUENTA = [
    ("GET", "/perfil"), ("PUT", "/perfil"), ("POST", "/perfil/direcciones"), ("PUT", "/perfil/direcciones/1"),
    ("DELETE", "/perfil/direcciones/1"), ("GET", "/carrito"), ("PUT", "/carrito"), ("GET", "/pedidos"),
    ("PUT", "/usuarios/yo/contraseña"),
]  # fmt: skip
ABIERTAS = {
    ("GET", "/"), ("GET", "/health"), ("GET", "/tienda"), ("GET", "/entregas"), ("GET", "/categorias"),
    ("GET", "/productos"), ("GET", "/productos/1"), ("POST", "/login"), ("POST", "/registro"),
    ("POST", "/usuarios/pin"), ("POST", "/usuarios/pin/entrar"), ("POST", "/pedidos"),
    ("GET", "/pedidos/{codigo}"), ("POST", "/pedidos/{codigo}/cancelar"),
    ("POST", "/pedidos/{codigo}/paypal"), ("POST", "/pedidos/{codigo}/paypal/captura"),
}  # fmt: skip


def test_toda_ruta_esta_clasificada() -> None:
    assert set(RUTAS) == set(ADMINISTRACION) | set(DE_CUENTA) | ABIERTAS


@pytest.mark.parametrize(("metodo", "ruta"), ADMINISTRACION + DE_CUENTA)
def test_sin_sesion(cliente: TestClient, metodo: str, ruta: str) -> None:
    assert cliente.request(metodo, ruta).status_code == 401


@pytest.mark.parametrize(("metodo", "ruta"), ADMINISTRACION)
def test_un_cliente_no_administra(laura: Persona, metodo: str, ruta: str) -> None:
    assert laura.navegador.request(metodo, ruta).status_code == 403
