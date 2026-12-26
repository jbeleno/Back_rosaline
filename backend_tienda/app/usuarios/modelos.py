from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import TIMESTAMP, CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..nucleo.base_datos import Base

if TYPE_CHECKING:
    from ..clientes.modelos import Cliente


class Rol(StrEnum):
    cliente = "cliente"
    admin = "admin"
    super_admin = "super_admin"


ADMINISTRACION = (Rol.admin, Rol.super_admin)


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint("rol IN ('cliente', 'admin', 'super_admin')", name="check_rol_valido"),
        CheckConstraint("email_verificado IN ('S', 'N')", name="check_email_verificado"),
    )

    id_usuario: Mapped[int] = mapped_column(primary_key=True, index=True)
    correo: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    contraseña: Mapped[str] = mapped_column(String(255))
    rol: Mapped[str] = mapped_column(String(50), default=Rol.cliente)
    fecha_creacion: Mapped[datetime] = mapped_column(TIMESTAMP)
    email_verificado: Mapped[str] = mapped_column(String(1), default="N")

    token_confirmacion: Mapped[str | None] = mapped_column(String(6), index=True)
    token_confirmacion_expira: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    intentos_confirmacion: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    token_reset: Mapped[str | None] = mapped_column(String(6))
    token_reset_expira: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    intentos_reset: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    login_intentos: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    login_bloqueado_hasta: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    pin_fallos: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    pin_bloqueado_hasta: Mapped[datetime | None] = mapped_column(TIMESTAMP)

    cliente: Mapped[Cliente | None] = relationship(viewonly=True)

    @property
    def verificado(self) -> bool:
        return self.email_verificado == "S"

    @property
    def nombre(self) -> str:
        """Cómo saludar a quien tiene la cuenta: su nombre, o el correo si aún no dio perfil."""
        if self.cliente:
            return f"{self.cliente.nombre} {self.cliente.apellido}"
        return self.correo.split("@")[0]
