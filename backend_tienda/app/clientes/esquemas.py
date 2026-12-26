from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..usuarios.esquemas import Usuario

Nombre = Annotated[str, StringConstraints(min_length=1, max_length=100, strip_whitespace=True)]


class ClienteBase(BaseModel):
    nombre: Nombre
    apellido: Nombre
    telefono: Annotated[str, Field(max_length=20, pattern=r"^\+?[\d\s-]+$")] | None = None
    direccion: Annotated[str, Field(max_length=255)] | None = None


class ClienteCreate(ClienteBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_usuario": 1,
                "nombre": "Juan",
                "apellido": "Pérez",
                "telefono": "+1234567890",
                "direccion": "Calle Principal 123",
            }
        }
    )

    id_usuario: int = Field(gt=0, description="ID del usuario asociado")


class Cliente(ClienteBase):
    model_config = ConfigDict(from_attributes=True)

    id_cliente: int
    fecha_registro: datetime
    usuario: Usuario
