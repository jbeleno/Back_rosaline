"""
Migraciones y auditoría contra PostgreSQL real (los triggers no existen en SQLite).

Se ejecutan solo si TEST_POSTGRES_URL apunta a una base vacía y desechable.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.nucleo.base_datos import get_db
from app.usuarios import consultas, cuentas
from tests.conftest import crear_cuenta

URL = os.getenv("TEST_POSTGRES_URL")
RAIZ = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(not URL, reason="define TEST_POSTGRES_URL para probar contra PostgreSQL")


def alembic(*args):
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=RAIZ,
        env={**os.environ, "DATABASE_URL": URL},
        check=True,
    )


@pytest.fixture
def sesiones():
    alembic("upgrade", "head")
    engine = create_engine(URL)
    try:
        yield sessionmaker(bind=engine)
    finally:
        engine.dispose()
        alembic("downgrade", "base")


def test_las_migraciones_dejan_el_esquema_de_los_modelos(sesiones):
    alembic("check")


def test_la_auditoria_guarda_quien_hizo_cada_cambio(sesiones):
    def get_db_postgres():
        with sesiones() as db:
            yield db

    with sesiones() as db:
        admin_id = crear_cuenta(db, "admin@example.com", "admin").id_usuario

    app.dependency_overrides[get_db] = get_db_postgres
    try:
        client = TestClient(app)
        login = client.post("/login", json={"correo": "admin@example.com", "contraseña": "password123"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        categoria = client.post(
            "/categorias/", json={"nombre": "Tradicional", "descripcion_corta": "d"}, headers=headers
        ).json()
        for nombre in ("Oreo", "Avena"):
            client.post(
                "/productos/",
                json={
                    "id_categoria": categoria["id_categoria"],
                    "nombre": nombre,
                    "descripcion": "d",
                    "cantidad": 1,
                    "precio": 1,
                },
                headers=headers,
            )
    finally:
        app.dependency_overrides.clear()

    with sesiones() as db:
        filas = db.execute(
            text(
                "SELECT tabla_nombre, registro_id, usuario_id, endpoint FROM audit_log "
                "WHERE tabla_nombre IN ('categorias', 'productos') ORDER BY id_audit"
            )
        ).all()

    assert [tuple(f) for f in filas] == [
        ("categorias", 1, admin_id, "POST /categorias/"),
        ("productos", 1, admin_id, "POST /productos/"),
        ("productos", 2, admin_id, "POST /productos/"),
    ]


def test_audit_log_no_guarda_contrasenas_ni_pines(sesiones):
    def con_secretos():
        with sesiones() as db:
            return db.execute(
                text(
                    "SELECT count(*) FROM audit_log WHERE concat(datos_anteriores, datos_nuevos, cambios) "
                    "~ '\"(contraseña|token_confirmacion|token_reset)\"'"
                )
            ).scalar()

    alembic("downgrade", "d4e5f6a7b8c9")
    with sesiones() as db:
        cuentas.crear(db, "antes@example.com", "password123")
    assert con_secretos() == 1

    alembic("upgrade", "head")
    assert con_secretos() == 0

    with sesiones() as db:
        usuario, _ = cuentas.crear(db, "ya@example.com", "password123")
        cuentas.pedir_recuperacion(db, usuario.correo)
    assert con_secretos() == 0


def test_los_intentos_de_acceso_no_llenan_la_auditoria(sesiones):
    def get_db_postgres():
        with sesiones() as db:
            yield db

    def filas():
        with sesiones() as db:
            return db.execute(text("SELECT count(*) FROM audit_log WHERE tabla_nombre = 'usuarios'")).scalar()

    with sesiones() as db:
        crear_cuenta(db, "ana@example.com")
    antes = filas()

    app.dependency_overrides[get_db] = get_db_postgres
    try:
        client = TestClient(app)
        for contraseña in ("mala-contraseña", "password123"):
            client.post("/login", json={"correo": "ana@example.com", "contraseña": contraseña})
    finally:
        app.dependency_overrides.clear()
    assert filas() == antes

    with sesiones() as db:
        usuario = consultas.por_correo(db, "ana@example.com")
        cuentas.cambiar_contraseña(db, usuario.id_usuario, "password123", "otra-password-123")
    assert filas() == antes + 1
