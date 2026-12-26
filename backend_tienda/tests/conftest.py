import os
import tempfile
from collections.abc import Iterator

import pytest

from .postgres import url

os.environ |= {
    "DATABASE_URL": url(),
    "SECRET_KEY": "clave-solo-para-pruebas-0123456789abcdef",
    "ENVIRONMENT": "development",
    "CORS_ORIGINS": "http://localhost:3000",
    "FRONTEND_URL": "http://localhost:3000",
    "MEDIOS_DIR": tempfile.mkdtemp(prefix="rosaline-medios-"),
    "MONEDA": "USD",
    "COSTO_DOMICILIO": "2.50",
    "REVISAR_RESERVAS_SEGUNDOS": "0",
    "SMTP_USER": "",
    "SMTP_PASSWORD": "",
    "PAYPAL_CLIENT_ID": "",
    "PAYPAL_CLIENT_SECRET": "",
    "PAYPAL_SIMULADO": "false",
}

from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from app.main import app
from app.modelos import Base, Categoria, Producto
from app.nucleo import correo
from app.nucleo.ajustes import RAIZ
from app.nucleo.base_datos import SessionLocal, engine
from app.pagos.servicio import pasarela
from app.usuarios import claves

from . import datos
from .paypal_falso import PayPalFalso

claves.RONDAS = 4
VACIAR = text(f"TRUNCATE {', '.join(Base.metadata.tables)} RESTART IDENTITY CASCADE")


@pytest.fixture(scope="session", autouse=True)
def _esquema() -> None:
    with engine.begin() as conexion:
        conexion.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config(RAIZ / "alembic.ini"), "head")


@pytest.fixture(autouse=True)
def _base_vacia(_esquema: None) -> Iterator[None]:
    yield
    pasarela.cache_clear()
    with engine.begin() as conexion:
        conexion.execute(VACIAR)


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as sesion:
        yield sesion


@pytest.fixture
def cliente() -> TestClient:
    """El navegador de alguien sin cuenta."""
    return TestClient(app)


@pytest.fixture
def buzon(monkeypatch: pytest.MonkeyPatch) -> list[datos.Mensaje]:
    """Los correos que se habrían enviado."""
    mensajes: list[datos.Mensaje] = []

    def guardar(para: str, asunto: str, parrafos: list[str], destacado: str | None = None) -> bool:
        mensajes.append(datos.Mensaje(para, asunto, parrafos, destacado))
        return True

    monkeypatch.setattr(correo, "enviar", guardar)
    return mensajes


@pytest.fixture
def laura(db: Session) -> datos.Persona:
    return datos.persona(db, "laura@ejemplo.com")


@pytest.fixture
def otra(db: Session) -> datos.Persona:
    return datos.persona(db, "otra@ejemplo.com")


@pytest.fixture
def admin(db: Session) -> datos.Persona:
    return datos.persona(db, "admin@ejemplo.com", rol="admin")


@pytest.fixture
def superadmin(db: Session) -> datos.Persona:
    return datos.persona(db, "super@ejemplo.com", rol="super_admin")


@pytest.fixture
def categoria(db: Session) -> Categoria:
    fila = Categoria(nombre="Tradicional", descripcion_corta="Las de siempre", activa=True)
    db.add(fila)
    db.commit()
    return fila


@pytest.fixture
def galleta(db: Session, categoria: Categoria) -> Producto:
    """De vitrina: 3.50 la unidad y quedan cinco."""
    return datos.producto(db, categoria, "Oreo", "3.50", existencias=5)


@pytest.fixture
def torta(db: Session, categoria: Categoria) -> Producto:
    """Por encargo, con dos días."""
    return datos.producto(db, categoria, "Torta de cumpleaños", "30.00", dias_antelacion=2)


@pytest.fixture
def paypal(monkeypatch: pytest.MonkeyPatch) -> Iterator[PayPalFalso]:
    with PayPalFalso() as servidor:
        servidor.configurar(monkeypatch)
        yield servidor
