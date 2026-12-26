"""
Límite de repeticiones por origen.

Se cuenta antes de comprobar nada y con una sola sentencia, para que las peticiones en paralelo
no se salten el límite. La clave lleva siempre la red de quien lo intenta: quien falla con el
correo de otra persona no la deja a ella sin poder entrar.
"""

from datetime import timedelta
from ipaddress import ip_address, ip_network

from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..nucleo.errores import DemasiadosIntentos
from ..nucleo.reloj import ahora
from .modelos import Intentos

CUARTO_DE_HORA = timedelta(minutes=15)
HORA = timedelta(hours=1)


def red(ip: str) -> str:
    """Una conexión IPv6 dispone de un /64 entero: cuenta como una sola dirección."""
    try:
        return str(ip_network(f"{ip}/64", strict=False)) if ip_address(ip).version == 6 else ip
    except ValueError:
        return ip


def contar(db: Session, clave: str, maximo: int, ventana: timedelta) -> None:
    """Anota un intento. Al pasar del máximo corta hasta que acabe la ventana."""
    momento = ahora()
    nueva = insert(Intentos).values(clave=clave[:200], cuenta=1, hasta=momento + ventana)
    caducada = Intentos.hasta <= momento
    cuenta = db.scalar(
        nueva.on_conflict_do_update(
            index_elements=[Intentos.clave],
            set_={
                "cuenta": case((caducada, 1), else_=Intentos.cuenta + 1),
                "hasta": case((caducada, nueva.excluded.hasta), else_=Intentos.hasta),
            },
        ).returning(Intentos.cuenta)
    )
    db.commit()
    if cuenta is not None and cuenta > maximo:
        raise DemasiadosIntentos


def olvidar(db: Session, clave: str) -> None:
    db.execute(delete(Intentos).where(Intentos.clave == clave[:200]))
    db.commit()


def limpiar(db: Session) -> None:
    db.execute(delete(Intentos).where(Intentos.hasta <= ahora()))
    db.commit()
