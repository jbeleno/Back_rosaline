"""Monta la aplicación: middleware, respuestas de error y las rutas de cada dominio."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute

from .agenda import rutas as agenda
from .auditoria import rutas as auditoria
from .carritos import rutas as carritos
from .catalogo import rutas as catalogo
from .catalogo import rutas_admin as catalogo_admin
from .clientes import rutas as clientes
from .clientes import rutas_admin as clientes_admin
from .nucleo import (
    autoria,  # noqa: F401  escucha las sesiones para la auditoría
    medios,
)
from .nucleo import rutas as sistema
from .nucleo.ajustes import ajustes
from .nucleo.respuestas import registrar_respuestas_de_error
from .pedidos import liberador
from .pedidos import rutas as pedidos
from .pedidos import rutas_admin as pedidos_admin
from .usuarios import rutas_cuentas, rutas_sesion

DOMINIOS = [
    sistema,
    rutas_sesion,
    clientes,
    catalogo,
    carritos,
    pedidos,
    pedidos_admin,
    agenda,
    catalogo_admin,
    clientes_admin,
    rutas_cuentas,
    auditoria,
]

logging.basicConfig(
    level=ajustes().log_level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s"
)


@asynccontextmanager
async def _ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
    vigilante = asyncio.create_task(liberador.vigilar()) if ajustes().revisar_reservas_segundos else None
    yield
    if vigilante:
        vigilante.cancel()
        with suppress(asyncio.CancelledError):
            await vigilante


def _nombre_de_operacion(ruta: APIRoute) -> str:
    """`pedidos_comprar`: de aquí salen los nombres de los tipos que genera el frontend."""
    return f"{ruta.endpoint.__module__.removeprefix('app.').replace('.', '_')}_{ruta.name}"


app = FastAPI(
    title="API Rosaline Bakery",
    summary="Catálogo, pedidos por encargo y administración de la pastelería.",
    version="2.0.0",
    lifespan=_ciclo_de_vida,
    generate_unique_id_function=_nombre_de_operacion,
)

registrar_respuestas_de_error(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ajustes().origenes_cors,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=86400,
)
medios.servir(app)
for dominio in DOMINIOS:
    app.include_router(dominio.rutas)
