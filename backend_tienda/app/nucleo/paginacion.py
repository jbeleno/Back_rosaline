from typing import Annotated, Any

from fastapi import Depends, Query
from sqlalchemy import Select


class Paginacion:
    def __init__(
        self,
        skip: Annotated[int, Query(ge=0, description="Número de registros a saltar (paginación)")] = 0,
        limit: Annotated[int, Query(ge=1, le=100, description="Número máximo de registros a retornar")] = 100,
    ):
        self.skip = skip
        self.limit = limit

    def aplicar[S: Select[*tuple[Any, ...]]](self, consulta: S) -> S:
        return consulta.offset(self.skip).limit(self.limit)


Pagina = Annotated[Paginacion, Depends()]
