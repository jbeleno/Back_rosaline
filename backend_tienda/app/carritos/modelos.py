from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from ..nucleo.base_datos import Base


class LineaCarrito(Base):
    """El carrito de una cuenta son sus líneas; el precio es siempre el del catálogo."""

    __tablename__ = "lineas_carrito"
    __table_args__ = (CheckConstraint("cantidad BETWEEN 1 AND 100", name="check_linea_carrito_cantidad"),)

    id_usuario: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), primary_key=True
    )
    id_producto: Mapped[int] = mapped_column(
        ForeignKey("productos.id_producto", ondelete="CASCADE"), primary_key=True, index=True
    )
    cantidad: Mapped[int]
