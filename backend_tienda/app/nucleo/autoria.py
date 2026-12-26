"""
Dice a PostgreSQL quién escribe, para que el trigger de auditoría lo anote.

Los datos van en `Session.info`; se pasan a la transacción justo antes de su primera escritura
y desaparecen con ella.
"""

from typing import Any

from sqlalchemy import event, text
from sqlalchemy.orm import ORMExecuteState, Session

CAMPOS = ("usuario_id", "usuario_email", "ip", "endpoint")
ANOTAR = text("SELECT " + ", ".join(f"set_config('app.{campo}', :{campo}, true)" for campo in CAMPOS))


def origen(db: Session) -> dict[str, Any]:
    """Para una tarea de fondo: su sesión es otra y no sabe de qué petición viene."""
    return {campo: db.info[campo] for campo in CAMPOS if campo in db.info}


def _anotar(db: Session) -> None:
    transaccion = db.get_transaction()
    if not db.info or db.info.get("anotada") is transaccion:
        return
    db.info["anotada"] = transaccion
    db.connection().execute(ANOTAR, {campo: str(db.info.get(campo, "")) for campo in CAMPOS})


@event.listens_for(Session, "before_flush")
def _al_guardar(db: Session, *_: Any) -> None:
    _anotar(db)


@event.listens_for(Session, "do_orm_execute")
def _al_ejecutar(estado: ORMExecuteState) -> None:
    if estado.is_insert or estado.is_update or estado.is_delete:
        _anotar(estado.session)
