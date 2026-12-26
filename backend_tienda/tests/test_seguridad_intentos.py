from datetime import timedelta

import pytest

from app import crud, intentos, models, schemas
from app.clock import utcnow
from tests.conftest import cabeceras, crear_cuenta

CORREO = "ana@example.com"


def login(client, contraseña):
    return client.post("/login", json={"correo": CORREO, "contraseña": contraseña})


def test_la_cuenta_se_bloquea_tras_varios_fallos_de_login(client, db_session):
    crear_cuenta(db_session, CORREO)
    for _ in range(5):
        assert login(client, "mala-contraseña").status_code == 401

    assert login(client, "password123").status_code == 429


def test_el_bloqueo_de_login_caduca(client, db_session):
    usuario = crear_cuenta(db_session, CORREO)
    for _ in range(5):
        login(client, "mala-contraseña")
    db_session.refresh(usuario)
    usuario.login_bloqueado_hasta = utcnow() - timedelta(seconds=1)
    db_session.commit()

    assert login(client, "password123").status_code == 200


def test_entrar_bien_reinicia_la_cuenta_de_fallos(client, db_session):
    crear_cuenta(db_session, CORREO)
    for _ in range(3):
        for _ in range(4):
            login(client, "mala-contraseña")
        assert login(client, "password123").status_code == 200


@pytest.fixture
def pendiente(db_session):
    return crud.crear_usuario(db_session, schemas.UsuarioCreate(correo=CORREO, contraseña="password123"))


def otro_pin(pin):
    return f"{(int(pin) + 1) % 1_000_000:06d}"


def confirmar(client, pin):
    return client.post("/usuarios/confirmar-cuenta", json={"correo": CORREO, "pin": pin})


def test_el_pin_de_confirmacion_se_invalida_tras_varios_fallos(client, pendiente):
    pin = pendiente.token_confirmacion
    for _ in range(5):
        assert confirmar(client, otro_pin(pin)).status_code == 400

    assert confirmar(client, pin).status_code == 400


@pytest.mark.parametrize("ruta", ["/usuarios/validar-pin", "/usuarios/cambiar-contraseña"])
def test_el_pin_de_recuperacion_se_invalida_tras_varios_fallos(client, db_session, ruta):
    crear_cuenta(db_session, CORREO)
    pin = crud.generar_pin_recuperacion(db_session, CORREO)
    datos = {"correo": CORREO, "nueva_contraseña": "otra-password-123"}
    for _ in range(5):
        client.post(ruta, json={**datos, "pin": otro_pin(pin)})

    response = client.post("/usuarios/validar-pin", json={"correo": CORREO, "pin": pin})

    assert response.json()["valido"] is False


def test_pedir_pines_nuevos_no_da_intentos_sin_fin(client, db_session, pendiente):
    for _ in range(2):
        pin = crud.regenerar_token_confirmacion(db_session, CORREO)
        for _ in range(5):
            confirmar(client, otro_pin(pin))

    pin = crud.regenerar_token_confirmacion(db_session, CORREO)

    assert confirmar(client, pin).status_code == 429


def test_cambiar_la_contrasena_con_pin_desbloquea_el_login(client, db_session):
    crear_cuenta(db_session, CORREO)
    for _ in range(5):
        login(client, "mala-contraseña")
    pin = crud.generar_pin_recuperacion(db_session, CORREO)

    client.post(
        "/usuarios/cambiar-contraseña",
        json={"correo": CORREO, "pin": pin, "nueva_contraseña": "otra-password-123"},
    )

    assert cabeceras(client, CORREO, "otra-password-123")


def test_el_pin_sale_de_secrets(monkeypatch):
    monkeypatch.setattr(intentos.secrets, "randbelow", lambda limite: 42)

    assert intentos.generar_pin() == "000042"
    assert models.Usuario.intentos_reset.default.arg == 0
