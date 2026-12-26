"""Tokens JWT de acceso."""

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from ..nucleo.ajustes import ajustes

ALGORITMO = "HS256"


def _clave() -> str:
    return ajustes().secret_key.get_secret_value()


def emitir(id_usuario: int, correo: str, rol: str, duracion: timedelta | None = None) -> str:
    vida = duracion or timedelta(minutes=ajustes().access_token_expire_minutes)
    datos = {"sub": correo, "id_usuario": id_usuario, "rol": rol, "exp": datetime.now(UTC) + vida}
    return jwt.encode(datos, _clave(), algorithm=ALGORITMO)


def leer(token: str) -> dict[str, Any] | None:
    """El contenido del token, o None si caducó o no lo firmamos nosotros."""
    try:
        return jwt.decode(token, _clave(), algorithms=[ALGORITMO])
    except jwt.InvalidTokenError:
        return None
