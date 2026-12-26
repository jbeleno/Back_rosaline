from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from ..nucleo.base_datos import Base


class Rol(StrEnum):
    cliente = "cliente"
    admin = "admin"
    super_admin = "super_admin"


ADMINISTRACION = (Rol.admin, Rol.super_admin)


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint("rol IN ('cliente', 'admin', 'super_admin')", name="check_rol_valido"),
        Index("uq_usuarios_correo", func.lower("correo"), unique=True),
    )

    id_usuario: Mapped[int] = mapped_column(primary_key=True)
    correo: Mapped[str] = mapped_column(String(255))
    # Vacía hasta que se confirma el correo
    contraseña: Mapped[str | None] = mapped_column(String(255))
    rol: Mapped[str] = mapped_column(String(20), default=Rol.cliente)
    fecha_creacion: Mapped[datetime]
    verificado: Mapped[bool] = mapped_column(default=False)
    # Un token emitido antes de este momento ya no vale
    sesiones_desde: Mapped[datetime | None]


class Pin(Base):
    """El último PIN enviado a una cuenta. Se guarda su huella, no el PIN."""

    __tablename__ = "pines"

    id_usuario: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), primary_key=True
    )
    huella: Mapped[str] = mapped_column(String(64))
    expira: Mapped[datetime]
    fallos: Mapped[int] = mapped_column(default=0)


class Intentos(Base):
    """Cuántas veces se ha intentado algo dentro de una ventana de tiempo."""

    __tablename__ = "intentos"

    clave: Mapped[str] = mapped_column(String(200), primary_key=True)
    cuenta: Mapped[int]
    hasta: Mapped[datetime] = mapped_column(index=True)
