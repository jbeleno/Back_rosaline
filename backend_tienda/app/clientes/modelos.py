from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..nucleo.base_datos import Base
from ..usuarios.modelos import Usuario


class Cliente(Base):
    __tablename__ = "clientes"

    id_cliente: Mapped[int] = mapped_column(primary_key=True)
    id_usuario: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), unique=True
    )
    nombre: Mapped[str] = mapped_column(String(255))
    apellido: Mapped[str] = mapped_column(String(255))
    telefono: Mapped[str | None] = mapped_column(String(20))
    fecha_registro: Mapped[datetime]

    usuario: Mapped[Usuario] = relationship(lazy="joined", innerjoin=True)
    direcciones: Mapped[list["Direccion"]] = relationship(
        lazy="selectin", order_by="Direccion.principal.desc(), Direccion.id_direccion", passive_deletes=True
    )

    @property
    def correo(self) -> str:
        return self.usuario.correo

    @property
    def verificado(self) -> bool:
        return self.usuario.verificado


class Direccion(Base):
    __tablename__ = "direcciones"
    __table_args__ = (
        Index("uq_direcciones_principal", "id_cliente", unique=True, postgresql_where=text("principal")),
        Index("ix_direcciones_id_cliente", "id_cliente"),
    )

    id_direccion: Mapped[int] = mapped_column(primary_key=True)
    id_cliente: Mapped[int] = mapped_column(ForeignKey("clientes.id_cliente", ondelete="CASCADE"))
    direccion: Mapped[str] = mapped_column(String(255))
    indicaciones: Mapped[str | None] = mapped_column(String(255))
    principal: Mapped[bool] = mapped_column(default=False)
