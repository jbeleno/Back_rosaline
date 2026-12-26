"""Hash de contraseñas con bcrypt."""

import secrets
from functools import cache

import bcrypt

RONDAS = 12


def _recortar(clave: str) -> bytes:
    # bcrypt solo usa 72 bytes y rechaza lo que pase de ahí
    return clave.encode()[:72]


def cifrar(clave: str) -> str:
    return bcrypt.hashpw(_recortar(clave), bcrypt.gensalt(RONDAS)).decode("ascii")


@cache
def _de_nadie() -> str:
    return cifrar(secrets.token_hex())


def coincide(clave: str, guardada: str | None) -> bool:
    """Sin contraseña guardada tarda lo mismo: el tiempo no dice si la cuenta existe."""
    acierta = bcrypt.checkpw(_recortar(clave), (guardada or _de_nadie()).encode("ascii"))
    return acierta and guardada is not None
