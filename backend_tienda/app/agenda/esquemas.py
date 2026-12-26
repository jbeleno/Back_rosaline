from datetime import date, time
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from ..nucleo.tipos import Opcional


class Franja(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    desde: time
    hasta: time
    disponible: bool


class Dia(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    fecha: date
    franjas: list[Franja]


class DatosCierre(BaseModel):
    motivo: Annotated[
        Annotated[str, StringConstraints(max_length=120, strip_whitespace=True)] | None, Opcional
    ] = None


class Cierre(DatosCierre):
    model_config = ConfigDict(from_attributes=True)

    fecha: date
