"""Cuerpos de acceso, confirmación y recuperación. Los nombres de clase salen en el OpenAPI."""

from typing import Annotated

from pydantic import BaseModel, Field

from .esquemas import Correo

Pin = Annotated[str, Field(min_length=6, max_length=6, pattern=r"^\d{6}$")]
NuevaContraseña = Annotated[str, Field(min_length=8, max_length=100, description="Nueva contraseña")]


class Mensaje(BaseModel):
    mensaje: str


class _SoloCorreo(BaseModel):
    correo: Correo


class ConfirmarCuentaRequest(_SoloCorreo):
    pin: Pin = Field(description="PIN de 6 dígitos recibido por email")


class ConfirmarCuentaResponse(Mensaje):
    email_verificado: bool


class ReenviarConfirmacionRequest(_SoloCorreo):
    pass


class ReenviarConfirmacionResponse(Mensaje):
    pass


class SolicitarRecuperacionRequest(_SoloCorreo):
    pass


class SolicitarRecuperacionResponse(Mensaje):
    pass


class ValidarPinRequest(_SoloCorreo):
    pin: Pin = Field(description="PIN de 6 dígitos")


class ValidarPinResponse(Mensaje):
    valido: bool


class CambiarContraseñaRequest(_SoloCorreo):
    pin: Pin = Field(description="PIN de 6 dígitos")
    nueva_contraseña: NuevaContraseña


class CambiarContraseñaResponse(Mensaje):
    pass


class CambiarContraseñaAutenticadoRequest(BaseModel):
    contraseña_actual: str = Field(description="Contraseña actual")
    nueva_contraseña: NuevaContraseña


class CambiarContraseñaAutenticadoResponse(Mensaje):
    pass
