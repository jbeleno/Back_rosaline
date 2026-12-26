from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict

from ..nucleo.tipos import Correo, Indicaciones, Nombre, Telefono, linea
from ..usuarios.modelos import Rol


class DatosDireccion(BaseModel):
    direccion: Annotated[str, linea(255, minimo=5)]
    indicaciones: Indicaciones = None
    principal: bool = False


class Direccion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_direccion: int
    direccion: str
    indicaciones: str | None
    principal: bool


class DatosCliente(BaseModel):
    nombre: Nombre
    apellido: Nombre
    telefono: Telefono | None = None


class Registro(DatosCliente):
    correo: Correo


class Cliente(DatosCliente):
    model_config = ConfigDict(from_attributes=True)

    # Lo guardado se devuelve como esté, aunque hoy no pasara la validación de entrada
    nombre: str
    apellido: str
    telefono: str | None = None
    id_cliente: int
    fecha_registro: datetime
    direcciones: list[Direccion]


class Perfil(BaseModel):
    id_usuario: int
    correo: str
    rol: Rol
    cliente: Cliente | None


class ClienteConCuenta(Cliente):
    id_usuario: int
    correo: str
    verificado: bool
