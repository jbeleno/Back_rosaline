from datetime import datetime
from decimal import Decimal

from sqlalchemy import TIMESTAMP, CheckConstraint, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..catalogo.modelos import Producto
from ..clientes.modelos import Cliente
from ..nucleo.base_datos import Base

ACTIVO = "activo"


class Carrito(Base):
    __tablename__ = "carrito"
    __table_args__ = (
        CheckConstraint("estado IN ('activo', 'inactivo', 'completado')", name="check_carrito_estado"),
        Index("idx_carrito_cliente_estado", "id_cliente", "estado"),
    )

    id_carrito: Mapped[int] = mapped_column(primary_key=True, index=True)
    id_cliente: Mapped[int] = mapped_column(ForeignKey("clientes.id_cliente", ondelete="CASCADE"), index=True)
    fecha_creacion: Mapped[datetime] = mapped_column(TIMESTAMP, nullable=True)
    estado: Mapped[str] = mapped_column(String(20), default=ACTIVO, index=True, nullable=True)

    cliente: Mapped[Cliente] = relationship(lazy="joined", innerjoin=True)


class DetalleCarrito(Base):
    __tablename__ = "detalle_carrito"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="check_detalle_carrito_cantidad"),
        CheckConstraint("cantidad <= 1000", name="check_detalle_carrito_cantidad_max"),
        CheckConstraint("precio_unitario > 0", name="check_detalle_carrito_precio"),
        CheckConstraint("subtotal >= 0", name="check_detalle_carrito_subtotal"),
    )

    id_detalle_carrito: Mapped[int] = mapped_column(primary_key=True, index=True)
    id_carrito: Mapped[int] = mapped_column(ForeignKey("carrito.id_carrito", ondelete="CASCADE"), index=True)
    id_producto: Mapped[int] = mapped_column(ForeignKey("productos.id_producto"))
    cantidad: Mapped[int] = mapped_column(default=1)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=True)

    carrito: Mapped[Carrito] = relationship(lazy="joined", innerjoin=True)
    producto: Mapped[Producto] = relationship(lazy="joined", innerjoin=True)
