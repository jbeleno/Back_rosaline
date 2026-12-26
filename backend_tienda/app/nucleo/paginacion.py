from typing import Annotated, Any

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


class Listado[T](BaseModel):
    datos: list[T]
    total: int


class Paginacion:
    def __init__(
        self,
        saltar: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
        limite: Annotated[int, Query(ge=1, le=100)] = 20,
    ):
        self.saltar = saltar
        self.limite = limite

    def listar(self, db: Session, consulta: Select[*tuple[Any, ...]]) -> dict[str, Any]:
        """Una página de la consulta y cuántas filas tiene en total, con la forma de `Listado`."""
        datos = db.scalars(consulta.offset(self.saltar).limit(self.limite)).all()
        if len(datos) < self.limite and (datos or not self.saltar):
            return {"datos": datos, "total": self.saltar + len(datos)}
        total = db.scalar(select(func.count()).select_from(consulta.order_by(None).subquery()))
        return {"datos": datos, "total": total}


Pagina = Annotated[Paginacion, Depends()]
