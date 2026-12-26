from collections.abc import Sequence
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..nucleo.reloj import hoy_en_la_tienda
from .calendario import ultimo_dia
from .modelos import Cierre


def cierres(db: Session) -> Sequence[Cierre]:
    hoy = hoy_en_la_tienda()
    return db.scalars(
        select(Cierre).where(Cierre.fecha.between(hoy, ultimo_dia(hoy))).order_by(Cierre.fecha)
    ).all()


def cerrar(db: Session, fecha: date, motivo: str | None) -> Cierre:
    db.execute(
        insert(Cierre)
        .values(fecha=fecha, motivo=motivo)
        .on_conflict_do_update(index_elements=[Cierre.fecha], set_={"motivo": motivo})
    )
    db.commit()
    # Sin releerlo: puede que alguien ya lo haya vuelto a abrir
    return Cierre(fecha=fecha, motivo=motivo)


def abrir(db: Session, fecha: date) -> None:
    db.execute(delete(Cierre).where(Cierre.fecha == fecha))
    db.commit()
