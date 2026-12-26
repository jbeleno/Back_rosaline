"""Monta la aplicación: middleware, respuestas de error y las rutas de cada dominio."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect

from .auditoria import rutas as auditoria
from .auditoria.contexto import registrar_auditoria
from .bajas import rutas as bajas
from .carritos import rutas as carritos
from .carritos import rutas_lineas as lineas_de_carrito
from .catalogo import rutas_categorias, rutas_productos
from .clientes import rutas as clientes
from .modelos import Base
from .nucleo import rutas as sistema
from .nucleo.ajustes import ajustes
from .nucleo.base_datos import engine
from .nucleo.openapi import DESCRIPCION, ETIQUETAS, documentar_seguridad
from .nucleo.respuestas import registrar_respuestas_de_error
from .pagos import rutas as pagos
from .pedidos import rutas as pedidos
from .pedidos import rutas_lineas as lineas_de_pedido
from .usuarios import rutas_sesion, rutas_usuarios

log = logging.getLogger(__name__)

DOMINIOS = [
    sistema,
    rutas_sesion,
    rutas_usuarios,
    clientes,
    bajas,
    rutas_categorias,
    rutas_productos,
    carritos,
    lineas_de_carrito,
    pedidos,
    lineas_de_pedido,
    pagos,
    auditoria,
]


def _crear_tablas_en_desarrollo() -> None:
    """Sin migraciones aplicadas, en desarrollo las tablas salen de los modelos."""
    if ajustes().environment == "development" and "alembic_version" not in inspect(engine).get_table_names():
        Base.metadata.create_all(bind=engine)
        log.warning("Tablas creadas a partir de los modelos. En producción usa «alembic upgrade head».")


@asynccontextmanager
async def _ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
    _crear_tablas_en_desarrollo()
    yield


app = FastAPI(
    title="API Rosaline Bakery",
    description=DESCRIPCION,
    version="1.0.0",
    contact={"name": "Soporte Rosaline Bakery", "email": "soporte@rosalinebakery.com"},
    license_info={"name": "Proprietary"},
    openapi_tags=ETIQUETAS,
    lifespan=_ciclo_de_vida,
)

registrar_respuestas_de_error(app)
registrar_auditoria(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ajustes().origenes_cors,
    # Con «*» el navegador no admite credenciales
    allow_credentials=ajustes().origenes_cors != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
documentar_seguridad(app)

for dominio in DOMINIOS:
    app.include_router(dominio.rutas)
