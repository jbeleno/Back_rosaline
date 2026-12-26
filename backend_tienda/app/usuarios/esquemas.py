from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .modelos import Rol

Correo = Annotated[EmailStr, Field(description="Correo electrónico del usuario")]


class UsuarioCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": {"correo": "cliente@ejemplo.com", "contraseña": "miPassword123"}}
    )

    correo: Correo
    contraseña: str = Field(
        min_length=8,
        max_length=100,
        description="Contraseña del usuario (mínimo 8 caracteres)",
        examples=["miPassword123"],
    )


class UsuarioUpdate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "correo": "nuevo@correo.com",
                "contraseña": "miPassword123",
                "rol": "admin",
                "email_verificado": "S",
            }
        }
    )

    correo: EmailStr | None = Field(None, description="Correo electrónico del usuario")
    contraseña: Annotated[str, Field(min_length=8, max_length=100)] | None = Field(
        None,
        description="Contraseña del usuario (mínimo 8 caracteres). Si se proporciona, se actualizará.",
        examples=["miPassword123"],
    )
    rol: str | None = Field(None, description="Rol del usuario")
    email_verificado: str | None = Field(
        None, description="Estado de verificación de email (S, N). Solo super_admin puede modificar esto."
    )

    @field_validator("rol")
    @classmethod
    def _rol_conocido(cls, rol: str | None) -> str | None:
        if rol and rol not in list(Rol):
            raise ValueError('El rol debe ser "cliente", "admin" o "super_admin"')
        return rol

    @field_validator("email_verificado")
    @classmethod
    def _verificado_conocido(cls, valor: str | None) -> str | None:
        if valor and valor not in ("S", "N"):
            raise ValueError('email_verificado debe ser "S" o "N"')
        return valor


class Usuario(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    correo: Correo
    rol: str
    id_usuario: int
    fecha_creacion: datetime
    email_verificado: str | None = "N"
