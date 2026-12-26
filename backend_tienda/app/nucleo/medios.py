"""Las fotos subidas. En producción las sirve nginx y esto no se usa."""

from pathlib import Path

from fastapi import FastAPI
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from .ajustes import ajustes


class _Inmutables(StaticFiles):
    """Cada foto tiene un nombre nuevo: el navegador puede guardarla para siempre."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        respuesta = await super().get_response(path, scope)
        respuesta.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return respuesta


def servir(app: FastAPI) -> None:
    carpeta: Path = ajustes().medios_dir
    carpeta.mkdir(parents=True, exist_ok=True)
    app.mount("/medios", _Inmutables(directory=carpeta), name="medios")
