"""Hash de contraseñas con bcrypt."""

import bcrypt

RONDAS = 12


def _recortar(clave: str) -> bytes:
    # bcrypt solo usa 72 bytes y rechaza lo que pase de ahí
    return clave.encode()[:72]


def cifrar(clave: str) -> str:
    return bcrypt.hashpw(_recortar(clave), bcrypt.gensalt(RONDAS)).decode("ascii")


def coincide(clave: str, guardada: str) -> bool:
    return bcrypt.checkpw(_recortar(clave), guardada.encode("ascii"))
