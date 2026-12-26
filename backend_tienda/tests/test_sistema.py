"""Configuración, correo, errores y arranque."""

import logging
import smtplib
from collections.abc import Callable
from email.message import EmailMessage

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import contrato, crear_superadmin, seed
from app.catalogo import consultas as catalogo
from app.catalogo.modelos import Producto
from app.main import app
from app.nucleo import correo
from app.nucleo.ajustes import Ajustes, ajustes
from app.nucleo.base_datos import engine

from .datos import CLAVE, Persona, compra, comprar

BIEN = {
    "database_url": "postgres://u:p@h/b",
    "secret_key": "x" * 32,
    "environment": "production",
    "cors_origins": "https://rosaline.example",
}


@pytest.mark.parametrize(
    "mal",
    [
        {"database_url": "sqlite:///x.db"},
        {"secret_key": "corta"},
        {"secret_key": "cambia-esta-clave-por-una-de-al-menos-32-caracteres"},
        {"cors_origins": "*"},
        {"paypal_simulado": True},
        {"paypal_client_id": "x", "paypal_api_url": "https://api-m.sandbox.paypal.com"},
        {"moneda": "pesos"},
        {"franjas": "08:00"},
        {"dias_cerrados": "sunday"},
    ],
)
def test_no_arranca_con_una_configuracion_que_no_vale(mal: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Ajustes(_env_file=None, **BIEN | mal)


def test_arranca_con_una_que_vale() -> None:
    assert Ajustes(_env_file=None, **BIEN).database_url == "postgresql+psycopg://u:p@h/b"


def test_salud(cliente: TestClient) -> None:
    assert cliente.get("/health").json() == {"estado": "ok"}


def test_un_fallo_inesperado_llega_con_cors_y_sin_detalles(
    galleta: object, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def romper(*_: object) -> None:
        raise RuntimeError("detalle interno")

    monkeypatch.setattr(catalogo, "en_venta", romper)
    navegador = TestClient(app, headers={"Origin": "http://localhost:3000"})
    respuesta = navegador.get("/productos")
    assert respuesta.status_code == 500
    assert respuesta.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "detalle interno" not in respuesta.text
    assert "detalle interno" in caplog.text


def test_un_valor_fuera_de_rango_es_un_422_no_un_500(cliente: TestClient, admin: Persona) -> None:
    assert admin.navegador.get("/admin/pedidos", params={"limite": -1}).status_code == 422
    assert cliente.get("/productos/99999999999999999999").status_code == 422


NULO = "a\x00b"


def test_los_caracteres_de_control_son_datos_que_no_valen(
    cliente: TestClient, admin: Persona, laura: Persona, galleta: Producto
) -> None:
    for campo in ("nombre", "nota", "indicaciones", "direccion", "telefono"):
        cuerpo = compra(cliente, (galleta, 1), **{campo: NULO})
        assert cliente.post("/pedidos", json=cuerpo).status_code == 422, campo
    registro = {"nombre": NULO, "apellido": "Ruiz", "correo": "ana@ejemplo.com"}
    assert cliente.post("/registro", json=registro).status_code == 422
    assert laura.navegador.put("/perfil", json={"nombre": "Ana", "apellido": "a\nb"}).status_code == 422
    assert admin.navegador.put("/admin/cierres/2030-01-01", json={"motivo": NULO}).status_code == 422
    for ruta in ("/admin/pedidos", "/admin/clientes", "/admin/usuarios"):
        assert admin.navegador.get(ruta, params={"buscar": NULO}).status_code == 422, ruta
    assert admin.navegador.get("/admin/auditoria", params={"tabla": NULO}).status_code == 422
    for metodo, ruta in (("GET", ""), ("POST", "/cancelar"), ("POST", "/paypal")):
        assert cliente.request(metodo, f"/pedidos/%00{ruta}").status_code == 404


def test_una_nota_puede_tener_varias_lineas(cliente: TestClient, galleta: Producto) -> None:
    pedido = comprar(cliente, (galleta, 1), nota="Sin nueces.\nGracias")
    assert pedido["contacto"]["nota"] == "Sin nueces.\nGracias"


def test_un_fallo_de_la_base_no_deja_datos_personales_en_el_registro(
    cliente: TestClient, laura: Persona, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    dato = laura.correo

    def romper(db: Session, *_: object) -> None:
        db.execute(text("SELECT :correo FROM no_existe"), {"correo": dato})

    monkeypatch.setattr(catalogo, "en_venta", romper)
    assert cliente.get("/productos").status_code == 500
    assert "no_existe" in caplog.text
    assert dato not in caplog.text


def test_la_conexion_se_suelta_antes_de_mandar_correos(
    cliente: TestClient, galleta: Producto, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    cuerpo = compra(cliente, (galleta, 1))
    db.close()
    ocupadas = []
    monkeypatch.setattr(correo, "enviar", lambda *_: ocupadas.append(engine.pool.checkedout()))  # type: ignore[attr-defined]
    assert cliente.post("/pedidos", json=cuerpo).status_code == 201
    assert ocupadas == [0]


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> list[EmailMessage]:
    enviados: list[EmailMessage] = []

    class Servidor:
        def __init__(self, _: str, __: int, timeout: float) -> None:
            assert timeout == correo.SEGUNDOS

        def __enter__(self) -> "Servidor":
            return self

        def __exit__(self, *_: object) -> None: ...

        starttls = login = lambda *_: None
        send_message: Callable[[object, EmailMessage], None] = lambda _, mensaje: enviados.append(mensaje)

    monkeypatch.setattr(smtplib, "SMTP", Servidor)
    monkeypatch.setattr(ajustes(), "smtp_user", "tienda@ejemplo.com")
    monkeypatch.setattr(ajustes(), "smtp_password", SecretStr("x"))
    return enviados


def test_el_correo_escapa_lo_que_escribe_el_cliente(smtp: list[EmailMessage]) -> None:
    assert correo.enviar("a@b.co", "Hola", ["Hola, <img src=x onerror=alert(1)>"], "1234")
    cuerpo = smtp[0].get_body(("html",)).get_content()
    assert "<img" not in cuerpo
    assert "&lt;img" in cuerpo


def test_un_fallo_de_smtp_se_registra_y_no_rompe(
    smtp: list[EmailMessage], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(smtplib, "SMTP", lambda *_, **__: (_ for _ in ()).throw(TimeoutError()))
    assert correo.enviar("a@b.co", "Hola", ["Hola"]) is False
    assert "No se pudo enviar" in caplog.text


def test_sin_smtp_el_codigo_sale_en_el_registro_solo_en_desarrollo(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        correo.enviar("a@b.co", "Tu código", ["x"], "12345678")
        assert "12345678" in caplog.text
        caplog.clear()
        monkeypatch.setattr(ajustes(), "environment", "production")
        correo.enviar("a@b.co", "Tu código", ["x"], "12345678")
        assert "12345678" not in caplog.text


@pytest.mark.parametrize("moneda", ["USD", "COP"])
def test_los_datos_de_ejemplo(
    cliente: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch, moneda: str
) -> None:
    monkeypatch.setattr(ajustes(), "moneda", moneda)
    assert seed.sembrar(db) is True
    assert seed.sembrar(db) is False
    productos = cliente.get("/productos").json()
    assert {p["precio"] > 1000 for p in productos} == {moneda == "COP"}
    assert all(cliente.get(p["imagen_url"]).status_code == 200 for p in productos)
    correo_admin, clave = seed.ADMIN
    assert (
        cliente.post("/login", json={"correo": correo_admin, "contraseña": clave}).json()["rol"]
        == "super_admin"
    )


def test_crear_y_ascender_un_superadmin(db: Session, cliente: TestClient, laura: Persona) -> None:
    for direccion in ("jefa@ejemplo.com", laura.correo):
        assert crear_superadmin.crear_superadmin(db, direccion, "ClaveNueva789").rol == "super_admin"
        cuerpo = {"correo": direccion, "contraseña": "ClaveNueva789"}
        assert cliente.post("/login", json=cuerpo).status_code == 200
    assert cliente.post("/login", json={"correo": laura.correo, "contraseña": CLAVE}).status_code == 401


def test_el_arranque_vigila_las_reservas(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from app.pedidos import liberador

    monkeypatch.setattr(ajustes(), "revisar_reservas_segundos", 0.01)
    pasadas: list[int] = []

    def fallar() -> None:
        pasadas.append(1)
        raise RuntimeError("una pasada mala no para las siguientes")

    monkeypatch.setattr(liberador, "_pasada", fallar)
    with TestClient(app) as cliente:
        while len(pasadas) < 3:
            cliente.get("/")
    assert "No se pudieron revisar las reservas" in caplog.text


def test_el_contrato_publicado_esta_al_dia() -> None:
    assert contrato.FICHERO.read_text(encoding="utf-8") == contrato.actual(), (
        "ejecuta `python -m app.contrato`"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"correo": "ana@ejemplo..com"}, "Ese correo no es válido"),
        ({"nombre": ""}, "Falta este dato"),
        ({"nombre": "a" * 300}, "Como mucho, 255 caracteres"),
        ({"telefono": "123"}, "Al menos, 7 caracteres"),
        ({"telefono": "no lo tengo"}, "Tiene algo que no se admite"),
        ({"modalidad": "domicilio"}, "Falta la dirección de entrega"),
        ({"entrega_fecha": "mañana"}, "Este dato no es válido"),
    ],
)
def test_lo_que_hay_que_corregir_se_dice_en_español(
    cliente: TestClient, galleta: Producto, cambios: dict[str, str], mensaje: str
) -> None:
    respuesta = cliente.post("/pedidos", json=compra(cliente, (galleta, 1)) | cambios)
    assert [error["mensaje"] for error in respuesta.json()["errores"]] == [mensaje]
