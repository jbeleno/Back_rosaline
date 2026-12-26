"""
Límite de intentos de contraseña y de PIN.

El intento se cuenta antes de comprobarlo y con una sola sentencia, para que las
peticiones en paralelo no se salten el límite.
"""

import secrets
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from . import models
from .clock import utcnow

MAX_LOGIN = 5
BLOQUEO_LOGIN = timedelta(minutes=15)
MAX_POR_PIN = 5
MAX_PIN_POR_CUENTA = 10
BLOQUEO_PIN = timedelta(hours=1)

PINES = {
    "confirmacion": ("token_confirmacion", "intentos_confirmacion"),
    "reset": ("token_reset", "intentos_reset"),
}


def generar_pin() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _sumar(db: Session, usuario: models.Usuario, contador: str, maximo: int) -> bool:
    columna = getattr(models.Usuario, contador)
    filas = db.query(models.Usuario).filter(
        models.Usuario.id_usuario == usuario.id_usuario, columna < maximo
    ).update({columna: columna + 1}, synchronize_session=False)
    db.commit()
    db.refresh(usuario)
    return bool(filas)


def _poner(db: Session, usuario: models.Usuario, **valores):
    # Sin pasar por el ORM: un contador no es un cambio que auditar
    db.query(models.Usuario).filter(models.Usuario.id_usuario == usuario.id_usuario).update(
        valores, synchronize_session=False
    )
    db.commit()
    db.refresh(usuario)


def _reservar(db: Session, usuario: models.Usuario, contador: str, bloqueo: str, maximo: int, duracion: timedelta):
    hasta = getattr(usuario, bloqueo)
    if hasta and utcnow() >= hasta:
        _poner(db, usuario, **{contador: 0, bloqueo: None})
    elif hasta:
        raise HTTPException(status_code=429, detail="Demasiados intentos. Vuelve a probar más tarde.")

    if not _sumar(db, usuario, contador, maximo):
        raise HTTPException(status_code=429, detail="Demasiados intentos. Vuelve a probar más tarde.")
    if getattr(usuario, contador) >= maximo:
        _poner(db, usuario, **{bloqueo: utcnow() + duracion})


def reservar_login(db: Session, usuario: models.Usuario):
    _reservar(db, usuario, "login_intentos", "login_bloqueado_hasta", MAX_LOGIN, BLOQUEO_LOGIN)


def limpiar_login(db: Session, usuario: models.Usuario):
    db.commit()
    _poner(db, usuario, login_intentos=0, login_bloqueado_hasta=None)


def comprobar_pin(db: Session, usuario: models.Usuario, tipo: str, pin: str) -> bool:
    """Compara el PIN; tras MAX_POR_PIN fallos lo invalida."""
    token, contador = PINES[tipo]
    guardado = getattr(usuario, token)
    if not guardado:
        return False

    _reservar(db, usuario, "pin_fallos", "pin_bloqueado_hasta", MAX_PIN_POR_CUENTA, BLOQUEO_PIN)
    if not _sumar(db, usuario, contador, MAX_POR_PIN):
        return False

    if secrets.compare_digest(guardado, pin):
        _poner(db, usuario, pin_fallos=0, pin_bloqueado_hasta=None, **{contador: 0})
        return True

    if getattr(usuario, contador) >= MAX_POR_PIN:
        setattr(usuario, token, None)
        db.commit()
    return False
