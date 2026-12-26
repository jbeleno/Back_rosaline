import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# La configuración se lee al importar la aplicación
os.environ["SECRET_KEY"] = "test_secret_key_for_testing_only_not_for_production"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["CORS_ORIGINS"] = "http://localhost:3000,http://test.local"

from app.catalogo import servicio as catalogo
from app.catalogo.esquemas import CategoriaCreate, ProductoCreate
from app.clientes import servicio as clientes
from app.clientes.esquemas import ClienteCreate
from app.main import app
from app.modelos import Base
from app.nucleo.base_datos import get_db
from app.usuarios import claves, cuentas
from app.usuarios.modelos import Rol

engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
SesionDePrueba = sessionmaker(bind=engine)


@pytest.fixture(autouse=True)
def bcrypt_rapido(monkeypatch):
    monkeypatch.setattr(claves, "RONDAS", 4)


@pytest.fixture
def db_session():
    Base.metadata.create_all(bind=engine)
    with SesionDePrueba() as db:
        yield db
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    # Sin «with»: el arranque real tocaría la base de DATABASE_URL, no la de la prueba
    yield TestClient(app)
    app.dependency_overrides.clear()


def crear_cuenta(db_session, correo, rol="cliente", contraseña="password123"):
    """Una cuenta ya confirmada: sin eso /login responde 403."""
    usuario, _ = cuentas.crear(db_session, correo, contraseña, Rol(rol))
    usuario.email_verificado = "S"
    db_session.commit()
    return usuario


def get_auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def pedir_token(client, correo, contraseña="password123"):
    return client.post("/login", json={"correo": correo, "contraseña": contraseña}).json()["access_token"]


def cabeceras(client, correo, contraseña="password123"):
    return get_auth_headers(pedir_token(client, correo, contraseña))


@pytest.fixture
def usuario_test(db_session):
    return crear_cuenta(db_session, "test@example.com")


@pytest.fixture
def usuario_admin_test(db_session):
    return crear_cuenta(db_session, "admin@example.com", "admin", "admin123")


@pytest.fixture
def cliente_test(db_session, usuario_test):
    return clientes.crear(
        db_session,
        ClienteCreate(
            id_usuario=usuario_test.id_usuario,
            nombre="Juan",
            apellido="Pérez",
            telefono="123456789",
            direccion="Calle Test 123",
        ),
    )


@pytest.fixture
def categoria_test(db_session):
    return catalogo.crear_categoria(
        db_session,
        CategoriaCreate(
            nombre="Electrónica",
            descripcion_corta="Dispositivos electrónicos",
            descripcion_larga="Todos los dispositivos electrónicos",
        ),
    )


@pytest.fixture
def producto_test(db_session, categoria_test):
    return catalogo.crear_producto(
        db_session,
        ProductoCreate(
            id_categoria=categoria_test.id_categoria,
            nombre="iPhone 15",
            descripcion="Smartphone de última generación",
            cantidad=50,
            precio=999.99,
        ),
    )


@pytest.fixture
def token_test(client, usuario_test):
    return pedir_token(client, usuario_test.correo)


@pytest.fixture
def token_admin_test(client, usuario_admin_test):
    return pedir_token(client, usuario_admin_test.correo, "admin123")
