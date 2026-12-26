"""Las migraciones conservan los datos de una base de la versión 1 y dejan el esquema de los modelos."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import CheckConstraint, Connection, text

from alembic import command
from app.modelos import Base
from app.nucleo.ajustes import RAIZ
from app.nucleo.base_datos import SessionLocal, engine

from .datos import persona

VERSION_1 = "e5f6a7b8c9d0"
DATOS = (Path(__file__).parent / "version_1.sql").read_text(encoding="utf-8")


@pytest.fixture
def base_antigua() -> Iterator[Config]:
    config = Config(RAIZ / "alembic.ini")
    _vaciar_esquema()
    command.upgrade(config, VERSION_1)
    with engine.begin() as conexion:
        conexion.exec_driver_sql(DATOS)
    yield config
    _vaciar_esquema()
    command.upgrade(config, "head")


def _vaciar_esquema() -> None:
    with engine.begin() as conexion:
        conexion.exec_driver_sql("DROP SCHEMA public CASCADE; CREATE SCHEMA public")


def _filas(conexion: Connection, consulta: str) -> list[tuple[object, ...]]:
    return [tuple(fila) for fila in conexion.execute(text(consulta))]


def test_los_datos_de_la_version_1_se_conservan(base_antigua: Config) -> None:
    command.upgrade(base_antigua, "head")
    with engine.connect() as c:
        assert _filas(c, "SELECT correo, verificado, contraseña FROM usuarios ORDER BY 1") == [
            ("Ana@ejemplo.com", True, "hash-ana"),
            ("beto@ejemplo.com", False, "hash-beto"),
        ]
        assert _filas(c, "SELECT direccion, principal FROM direcciones") == [("Calle 1 # 2-3", True)]
        assert _filas(c, "SELECT nombre, existencias, activo, dias_antelacion FROM productos ORDER BY 1") == [
            ("Oreo", 10, True, 0),
            ("Vieja", 0, False, 0),
        ]
        # 21:30 UTC, guardado sin zona
        assert _filas(
            c,
            """SELECT id_pedido, estado, metodo_pago, modalidad, nombre, correo, subtotal::text, total::text,
                moneda, (fecha_pedido AT TIME ZONE 'UTC')::text
                FROM pedidos WHERE id_pedido < 4 ORDER BY 1""",
        ) == [
            (
                1,
                "entregado",
                "paypal",
                "domicilio",
                "Ana Ruiz",
                "Ana@ejemplo.com",
                "10.00",
                "10.00",
                "USD",
                "2026-01-05 21:30:00",
            ),
            (
                2,
                "listo",
                "efectivo",
                "recogida",
                "Ana Ruiz",
                "Ana@ejemplo.com",
                "0.00",
                "0.00",
                "USD",
                "2026-01-06 10:00:00",
            ),
            (
                3,
                "pendiente",
                "paypal",
                "domicilio",
                "Ana Ruiz",
                "Ana@ejemplo.com",
                "3.50",
                "3.50",
                "USD",
                "2026-01-07 10:00:00",
            ),
        ]
        assert _filas(
            c, "SELECT id_pedido, nombre, cantidad, subtotal::text FROM lineas_pedido ORDER BY id_linea"
        ) == [
            (1, "Oreo", 2, "7.00"),
            (1, "Vieja", 1, "3.00"),
            (3, "Oreo", 1, "3.50"),
        ]
        assert _filas(c, "SELECT id_pedido, metodo, estado, orden, monto::text FROM pagos ORDER BY 1") == [
            (1, "paypal", "cobrado", "ORDEN-1", "10.00"),
            (3, "paypal", "en_revision", "ORDEN-3", "3.50"),
            (5, "paypal", "en_revision", None, "0.00"),
            (6, "paypal", "cobrado", None, "0.00"),
            (7, "tarjeta", "cobrado", None, "0.00"),
            (8, "paypal", "en_revision", "ORDEN-8", "0.00"),
            (9, "paypal", "cobrado", "ORDEN-9", "0.00"),
        ]
        assert _filas(c, "SELECT id_pedido, estado FROM historial_pedidos ORDER BY 1") == [
            (1, "entregado"),
            (2, "listo"),
            (3, "pendiente"),
            (4, "confirmado"),
            (5, "pendiente"),
            (6, "confirmado"),
            (7, "entregado"),
            (8, "pendiente"),
            (9, "confirmado"),
        ]


def test_los_pedidos_abiertos_de_la_version_1_se_pueden_atender(base_antigua: Config) -> None:
    command.upgrade(base_antigua, "head")
    with SessionLocal() as db:
        admin = persona(db, "admin@ejemplo.com", "admin").navegador

    def avisados(atencion: str) -> set[str]:
        pedidos = admin.get("/admin/pedidos", params={"atencion": atencion}).json()["datos"]
        return {pedido["fecha_pedido"][:10] for pedido in pedidos}

    assert avisados("atrasados") == {"2026-01-06", "2026-01-08", "2026-01-10", "2026-01-13"}
    assert avisados("por_revisar") == {"2026-01-07", "2026-01-09", "2026-01-12"}


def test_del_carrito_queda_el_ultimo_abierto_y_lo_demas_pasa_a_la_auditoria(base_antigua: Config) -> None:
    command.upgrade(base_antigua, "head")
    with engine.connect() as c:
        assert _filas(c, "SELECT id_usuario, id_producto, cantidad FROM lineas_carrito") == [(1, 1, 5)]
        archivados = """SELECT registro_id, jsonb_array_length(datos_anteriores -> 'lineas') FROM audit_log
            WHERE tabla_nombre = 'carrito' AND accion = 'DELETE' ORDER BY 1"""
        assert _filas(c, archivados) == [(1, 1), (3, 0)]


def test_dos_cuentas_con_el_mismo_correo_paran_la_migracion_sin_tocar_nada(base_antigua: Config) -> None:
    with engine.begin() as c:
        c.exec_driver_sql("UPDATE usuarios SET correo = 'ANA@ejemplo.com' WHERE id_usuario = 2")
    with pytest.raises(RuntimeError, match="1 correos"):
        command.upgrade(base_antigua, "head")
    with engine.connect() as c:
        assert _filas(c, "SELECT version_num FROM alembic_version") == [(VERSION_1,)]
        assert _filas(c, "SELECT count(*) FROM detalle_pedidos") == [(3,)]


def test_las_migraciones_dejan_el_esquema_de_los_modelos() -> None:
    with engine.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
        en_la_base = {
            nombre
            for (nombre,) in _filas(
                c, "SELECT conname FROM pg_constraint WHERE contype = 'c' AND conrelid <> 0"
            )
        }
    en_los_modelos = {
        str(regla.name)
        for tabla in Base.metadata.tables.values()
        for regla in tabla.constraints
        if isinstance(regla, CheckConstraint)
    }
    assert en_la_base == en_los_modelos
