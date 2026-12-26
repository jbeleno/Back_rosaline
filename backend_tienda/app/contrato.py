"""
Escribe el OpenAPI en `openapi.json`: `python -m app.contrato`.

El frontend genera de ahí sus tipos, y una prueba comprueba que el fichero está al día: así un
cambio de contrato se ve en el diff.
"""

import json

from .main import app
from .nucleo.ajustes import RAIZ

FICHERO = RAIZ / "openapi.json"


def actual() -> str:
    return json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    FICHERO.write_text(actual(), encoding="utf-8")
