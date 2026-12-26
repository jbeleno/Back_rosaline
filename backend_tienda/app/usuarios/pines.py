"""
PIN de un solo uso que se envía al correo.

Sirve igual para estrenar la cuenta que para recuperarla: demuestra que el correo es de quien lo
escribe, y quien lo demuestra elige la contraseña.
"""

import hashlib
import hmac
import secrets
from datetime import timedelta

from sqlalchemy import delete, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..nucleo.ajustes import ajustes
from ..nucleo.reloj import ahora
from .modelos import Pin

CIFRAS = 8
VIDA = timedelta(minutes=15)
# Entre todas las redes. Bajo, cualquiera podría anular el código de otra persona a base de fallar
FALLOS = 50


def _huella(id_usuario: int, pin: str) -> str:
    # Con clave: ocho cifras sin ella se sacan de la huella probando todas
    clave = ajustes().secret_key.get_secret_value().encode()
    return hmac.new(clave, f"pin:{id_usuario}:{pin}".encode(), hashlib.sha256).hexdigest()


def renovar(db: Session, id_usuario: int) -> str:
    """Genera un PIN; el anterior deja de valer."""
    pin = f"{secrets.randbelow(10**CIFRAS):0{CIFRAS}d}"
    datos = {"huella": _huella(id_usuario, pin), "expira": ahora() + VIDA, "fallos": 0}
    db.execute(
        insert(Pin)
        .values(id_usuario=id_usuario, **datos)
        .on_conflict_do_update(index_elements=[Pin.id_usuario], set_=datos)
    )
    return pin


def gastar(db: Session, id_usuario: int, pin: str) -> bool:
    """True si es el PIN enviado, que ya no vuelve a valer. Tras muchos fallos hay que pedir otro."""
    guardada = db.scalar(
        update(Pin)
        .where(Pin.id_usuario == id_usuario, Pin.expira > ahora(), Pin.fallos < FALLOS)
        .values(fallos=Pin.fallos + 1)
        .returning(Pin.huella)
    )
    acierta = guardada is not None and secrets.compare_digest(guardada, _huella(id_usuario, pin))
    if acierta:
        db.execute(delete(Pin).where(Pin.id_usuario == id_usuario))
    db.commit()
    return acierta
