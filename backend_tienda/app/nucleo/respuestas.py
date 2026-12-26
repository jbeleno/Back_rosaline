"""Qué recibe el cliente cuando algo falla. Los cuerpos son parte del contrato con el frontend."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .errores import ErrorDeNegocio
from .mensajes import en_palabras

log = logging.getLogger(__name__)


class ErrorInterno:
    """
    Convierte un fallo no controlado en un 500 con cuerpo.

    Va por dentro de CORS: si no, el navegador no dejaría al frontend leer la respuesta.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        empezada = False

        async def enviar(mensaje: Message) -> None:
            nonlocal empezada
            empezada = True
            await send(mensaje)

        try:
            await self.app(scope, receive, enviar)
        except Exception:
            log.exception("Error no controlado en %s %r", scope["method"], scope["path"])
            if empezada:
                raise
            respuesta = JSONResponse(
                {"detail": "Algo ha fallado en nuestro servidor. Inténtalo de nuevo."}, 500
            )
            await respuesta(scope, receive, send)


def registrar_respuestas_de_error(app: FastAPI) -> None:
    app.add_middleware(ErrorInterno)

    @app.exception_handler(ErrorDeNegocio)
    async def error_de_negocio(_: Request, error: ErrorDeNegocio) -> JSONResponse:
        return JSONResponse({"detail": error.detalle, **error.datos}, error.estado)

    @app.exception_handler(RequestValidationError)
    async def error_de_validacion(_: Request, error: RequestValidationError) -> JSONResponse:
        errores = [
            {
                "campo": ".".join(
                    str(parte) for parte in fallo["loc"] if parte not in ("body", "query", "path")
                ),
                "mensaje": en_palabras(fallo),
            }
            for fallo in error.errors()
        ]
        return JSONResponse({"detail": "Hay datos que revisar", "errores": errores}, 422)
