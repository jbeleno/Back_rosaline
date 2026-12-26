"""
Límite de intentos de contraseña y de PIN.

El intento se cuenta antes de comprobarlo y con una sola sentencia, para que las
peticiones en paralelo no se salten el límite.
"""

import secrets
from datetime import datetime, timedelta
from typing import Any, Literal, cast

from sqlalchemy import CursorResult, update
from sqlalchemy.orm import Session

from ..nucleo.errores import DemasiadosIntentos
from ..nucleo.reloj import ahora
from .modelos import Usuario

MAX_LOGIN = 5
BLOQUEO_LOGIN = timedelta(minutes=15)
MAX_POR_PIN = 5
MAX_PIN_POR_CUENTA = 10
BLOQUEO_PIN = timedelta(hours=1)

type TipoPin = Literal["confirmacion", "reset"]

PINES: dict[str, tuple[str, str]] = {
    "confirmacion": ("token_confirmacion", "intentos_confirmacion"),
    "reset": ("token_reset", "intentos_reset"),
}


def _sumar(db: Session, usuario: Usuario, contador: str, maximo: int) -> bool:
    columna = getattr(Usuario, contador)
    resultado = db.execute(
        update(Usuario)
        .where(Usuario.id_usuario == usuario.id_usuario, columna < maximo)
        .values({columna: columna + 1})
        .execution_options(synchronize_session=False)
    )
    db.commit()
    db.refresh(usuario)
    return cast("CursorResult[Any]", resultado).rowcount > 0


def _poner(db: Session, usuario: Usuario, **valores: int | datetime | None) -> None:
    # Sin pasar por el ORM: un contador no es un cambio que auditar
    db.execute(
        update(Usuario)
        .where(Usuario.id_usuario == usuario.id_usuario)
        .values(valores)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    db.refresh(usuario)


def _reservar(
    db: Session, usuario: Usuario, contador: str, bloqueo: str, maximo: int, duracion: timedelta
) -> None:
    hasta = getattr(usuario, bloqueo)
    if hasta and ahora() >= hasta:
        _poner(db, usuario, **{contador: 0, bloqueo: None})
    elif hasta:
        raise DemasiadosIntentos

    if not _sumar(db, usuario, contador, maximo):
        raise DemasiadosIntentos
    if getattr(usuario, contador) >= maximo:
        _poner(db, usuario, **{bloqueo: ahora() + duracion})


def reservar_login(db: Session, usuario: Usuario) -> None:
    _reservar(db, usuario, "login_intentos", "login_bloqueado_hasta", MAX_LOGIN, BLOQUEO_LOGIN)


def limpiar_login(db: Session, usuario: Usuario) -> None:
    db.commit()
    _poner(db, usuario, login_intentos=0, login_bloqueado_hasta=None)


def comprobar_pin(db: Session, usuario: Usuario, tipo: TipoPin, pin: str) -> bool:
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
