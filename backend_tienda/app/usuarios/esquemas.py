from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from ..nucleo.tipos import Correo
from .modelos import Rol
from .pines import CIFRAS

Contraseña = Annotated[str, Field(min_length=8, max_length=100)]


class Usuario(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_usuario: int
    correo: str
    rol: Rol
    verificado: bool
    fecha_creacion: datetime


class Acceso(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    correo: str
    rol: Rol


class Mensaje(BaseModel):
    mensaje: str


class Entrar(BaseModel):
    correo: Correo
    contraseña: Annotated[str, Field(min_length=1, max_length=100)]


class PedirPin(BaseModel):
    correo: Correo


class Credenciales(BaseModel):
    correo: Correo
    contraseña: Contraseña


class EntrarConPin(Credenciales):
    pin: Annotated[str, Field(pattern=rf"^\d{{{CIFRAS}}}$")]


class CambiarContraseña(BaseModel):
    actual: Annotated[str, Field(min_length=1, max_length=100)]
    nueva: Contraseña


class CambiarRol(BaseModel):
    rol: Rol
