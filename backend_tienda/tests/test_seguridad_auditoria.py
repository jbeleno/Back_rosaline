import pytest

from app import modelos
from app.nucleo.reloj import ahora
from tests.conftest import cabeceras, crear_cuenta


@pytest.mark.parametrize("url", ["/audit/", "/audit/usuarios/1"])
def test_la_auditoria_no_devuelve_secretos_de_filas_antiguas(client, db_session, url):
    crear_cuenta(db_session, "admin@example.com", "admin")
    datos = {
        "correo": "a@b.co",
        "contraseña": "$2b$hash",
        "token_confirmacion": "111111",
        "token_reset": "222222",
    }
    db_session.add(
        modelos.AuditLog(
            tabla_nombre="usuarios",
            registro_id=1,
            accion="UPDATE",
            fecha_accion=ahora(),
            datos_anteriores=datos,
            datos_nuevos=datos,
            cambios=datos,
        )
    )
    db_session.commit()

    fila = client.get(url, headers=cabeceras(client, "admin@example.com")).json()[0]

    for campo in ("datos_anteriores", "datos_nuevos", "cambios"):
        assert fila[campo] == {"correo": "a@b.co"}
