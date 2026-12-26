from datetime import date

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from ..nucleo.base_datos import Base


class Cierre(Base):
    """Un día suelto en el que la tienda no recibe pedidos."""

    __tablename__ = "cierres"

    fecha: Mapped[date] = mapped_column(primary_key=True)
    motivo: Mapped[str | None] = mapped_column(String(120))
