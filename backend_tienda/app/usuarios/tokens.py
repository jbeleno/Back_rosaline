"""Tokens JWT de acceso."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from ..nucleo.ajustes import ajustes
from ..nucleo.reloj import ahora

ALGORITMO = "HS256"


@dataclass(frozen=True, slots=True)
class Token:
    id_usuario: int
    emitido: datetime


def _clave() -> str:
    return ajustes().secret_key.get_secret_value()


def emitir(id_usuario: int) -> str:
    emitido = ahora()
    caduca = emitido + timedelta(minutes=ajustes().access_token_expire_minutes)
    # `iat` con decimales: cambiar la contraseña anula lo emitido hasta ese instante, no hasta ese segundo
    datos = {"sub": str(id_usuario), "iat": emitido.timestamp(), "exp": caduca}
    return jwt.encode(datos, _clave(), algorithm=ALGORITMO)


def leer(token: str) -> Token | None:
    """El contenido del token, o None si caducó o no lo firmamos nosotros."""
    try:
        datos = jwt.decode(
            token, _clave(), algorithms=[ALGORITMO], options={"require": ["sub", "iat", "exp"]}
        )
        return Token(int(datos["sub"]), datetime.fromtimestamp(datos["iat"], UTC))
    except (jwt.InvalidTokenError, ValueError):
        return None
