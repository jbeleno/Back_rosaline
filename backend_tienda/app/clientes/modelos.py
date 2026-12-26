from datetime import datetime

from sqlalchemy import TIMESTAMP, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..nucleo.base_datos import Base
from ..usuarios.modelos import Usuario


class Cliente(Base):
    __tablename__ = "clientes"

    id_cliente: Mapped[int] = mapped_column(primary_key=True, index=True)
    id_usuario: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), unique=True, index=True
    )
    nombre: Mapped[str] = mapped_column(String(255))
    apellido: Mapped[str] = mapped_column(String(255))
    telefono: Mapped[str | None] = mapped_column(String(15))
    direccion: Mapped[str | None] = mapped_column(Text)
    fecha_registro: Mapped[datetime] = mapped_column(TIMESTAMP, nullable=True)

    usuario: Mapped[Usuario] = relationship(lazy="joined", innerjoin=True)
