import pytest

from app import modelos
from app.crear_superadmin import crear_superadmin
from tests.conftest import cabeceras, crear_cuenta


@pytest.mark.parametrize("rol", ["admin", "super_admin", "lo-que-sea"])
def test_el_registro_publico_siempre_crea_clientes(client, db_session, rol):
    response = client.post(
        "/usuarios/", json={"correo": "nuevo@example.com", "contraseña": "password123", "rol": rol}
    )

    assert response.status_code == 201
    assert response.json()["rol"] == "cliente"
    assert db_session.query(modelos.Usuario).one().rol == "cliente"


@pytest.mark.parametrize("quien", ["propio", "de-un-cliente"])
def test_un_admin_no_asigna_roles(client, db_session, quien):
    admin = crear_cuenta(db_session, "admin@example.com", "admin")
    otro = crear_cuenta(db_session, "otro@example.com")
    objetivo = admin if quien == "propio" else otro

    response = client.put(
        f"/usuarios/{objetivo.id_usuario}",
        json={"rol": "super_admin"},
        headers=cabeceras(client, "admin@example.com"),
    )

    assert response.status_code == 403
    db_session.refresh(objetivo)
    assert objetivo.rol != "super_admin"


def test_un_admin_edita_sin_cambiar_el_rol(client, db_session):
    crear_cuenta(db_session, "admin@example.com", "admin")
    otro = crear_cuenta(db_session, "otro@example.com")

    response = client.put(
        f"/usuarios/{otro.id_usuario}",
        json={"correo": "cambiado@example.com", "rol": "cliente"},
        headers=cabeceras(client, "admin@example.com"),
    )

    assert response.status_code == 200


def test_un_super_admin_asigna_roles(client, db_session):
    crear_cuenta(db_session, "super@example.com", "super_admin")
    otro = crear_cuenta(db_session, "otro@example.com")

    response = client.put(
        f"/usuarios/{otro.id_usuario}", json={"rol": "admin"}, headers=cabeceras(client, "super@example.com")
    )

    assert response.status_code == 200
    assert response.json()["rol"] == "admin"


def test_un_token_antiguo_no_conserva_el_rol_retirado(client, db_session):
    admin = crear_cuenta(db_session, "admin@example.com", "admin")
    headers = cabeceras(client, "admin@example.com")
    admin.rol = "cliente"
    db_session.commit()

    assert client.get("/usuarios/", headers=headers).status_code == 403


def test_el_token_de_una_cuenta_borrada_deja_de_valer(client, db_session):
    admin = crear_cuenta(db_session, "admin@example.com", "admin")
    headers = cabeceras(client, "admin@example.com")
    db_session.delete(admin)
    db_session.commit()

    assert client.get("/usuarios/", headers=headers).status_code == 401


def test_crear_superadmin_cambia_la_contrasena_de_una_cuenta_ya_registrada(client, db_session):
    crear_cuenta(db_session, "jefa@example.com", contraseña="puesta-por-otro")

    crear_superadmin(db_session, "jefa@example.com", "la-buena-123")

    viejo = client.post("/login", json={"correo": "jefa@example.com", "contraseña": "puesta-por-otro"})
    assert viejo.status_code == 401
    headers = cabeceras(client, "jefa@example.com", "la-buena-123")
    assert client.get("/usuarios/me", headers=headers).json()["rol"] == "super_admin"
