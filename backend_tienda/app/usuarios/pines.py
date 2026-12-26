"""PIN de 6 dígitos para confirmar la cuenta o recuperar la contraseña."""

import secrets
from datetime import datetime, timedelta

from ..nucleo.reloj import ahora

VIDA = timedelta(minutes=15)


def generar() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def caducidad() -> datetime:
    return ahora() + VIDA
