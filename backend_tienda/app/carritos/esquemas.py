from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from ..nucleo.tipos import Id

Cantidad = Annotated[int, Field(ge=1, le=100)]


class Linea(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_producto: Id
    cantidad: Cantidad
