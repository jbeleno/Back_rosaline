"""Qué recibe el cliente cuando algo falla. Los cuerpos son parte del contrato con el frontend."""

import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .errores import ErrorDeNegocio

log = logging.getLogger(__name__)


def registrar_respuestas_de_error(app: FastAPI) -> None:
    @app.exception_handler(ErrorDeNegocio)
    async def error_de_negocio(_: Request, error: ErrorDeNegocio) -> JSONResponse:
        return JSONResponse({"detail": error.detalle}, error.estado)

    @app.exception_handler(RequestValidationError)
    async def error_de_validacion(_: Request, error: RequestValidationError) -> JSONResponse:
        errores = [
            {
                "field": " -> ".join(str(parte) for parte in fallo["loc"] if parte != "body"),
                "message": fallo["msg"],
                "type": fallo["type"],
            }
            for fallo in error.errors()
        ]
        cuerpo = {
            "detail": "Error de validación",
            "errors": errores,
            "message": f"Se encontraron {len(errores)} error(es) de validación",
        }
        return JSONResponse(cuerpo, 422)

    # Un handler de Exception respondería por fuera del middleware de CORS y el navegador no vería el error
    @app.middleware("http")
    async def error_interno(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        try:
            return await call_next(request)
        except Exception:
            log.exception("Error no controlado en %s %s", request.method, request.url.path)
            cuerpo = {
                "detail": "Error interno del servidor",
                "message": "Ha ocurrido un error inesperado. Por favor, intenta más tarde.",
            }
            return JSONResponse(cuerpo, 500)
