from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import TIMESTAMP, CheckConstraint, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..catalogo.modelos import Producto
from ..clientes.modelos import Cliente
from ..nucleo.base_datos import Base


class EstadoPedido(StrEnum):
    pendiente = "pendiente"
    pago_confirmado = "Pago confirmado"
    en_preparacion = "En preparación"
    en_domicilio = "En domicilio"
    listo_para_recoger = "Listo para recoger"
    entregado = "Entregado"


class MetodoPago(StrEnum):
    paypal = "PayPal"
    tarjeta = "Tarjeta"
    efectivo = "Efectivo"


def _en(columna: str, valores: type[StrEnum]) -> str:
    return f"{columna} IN ({', '.join(repr(valor.value) for valor in valores)})"


class Pedido(Base):
    __tablename__ = "pedidos"
    __table_args__ = (
        CheckConstraint(_en("estado", EstadoPedido), name="check_pedido_estado"),
        CheckConstraint(_en("metodo_pago", MetodoPago), name="check_metodo_pago"),
        UniqueConstraint("paypal_order_id", name="uq_pedidos_paypal_order_id"),
        Index("idx_pedido_cliente_estado", "id_cliente", "estado"),
        Index("idx_pedido_fecha_estado", "fecha_pedido", "estado"),
    )

    id_pedido: Mapped[int] = mapped_column(primary_key=True, index=True)
    id_cliente: Mapped[int] = mapped_column(ForeignKey("clientes.id_cliente", ondelete="CASCADE"), index=True)
    estado: Mapped[str] = mapped_column(String(20), default=EstadoPedido.pendiente, index=True, nullable=True)
    direccion_envio: Mapped[str] = mapped_column(Text)
    fecha_pedido: Mapped[datetime] = mapped_column(TIMESTAMP, index=True, nullable=True)
    metodo_pago: Mapped[str] = mapped_column(String(50), default=MetodoPago.paypal, nullable=True)
    paypal_order_id: Mapped[str | None] = mapped_column(String(64))

    cliente: Mapped[Cliente] = relationship(lazy="joined", innerjoin=True)


class DetallePedido(Base):
    __tablename__ = "detalle_pedidos"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="check_detalle_pedido_cantidad"),
        CheckConstraint("cantidad <= 1000", name="check_detalle_pedido_cantidad_max"),
        CheckConstraint("precio_unitario > 0", name="check_detalle_pedido_precio"),
        CheckConstraint("subtotal >= 0", name="check_detalle_pedido_subtotal"),
    )

    id_detalle: Mapped[int] = mapped_column(primary_key=True, index=True)
    id_pedido: Mapped[int] = mapped_column(ForeignKey("pedidos.id_pedido", ondelete="CASCADE"), index=True)
    id_producto: Mapped[int] = mapped_column(ForeignKey("productos.id_producto"))
    cantidad: Mapped[int] = mapped_column(default=1)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=True)

    pedido: Mapped[Pedido] = relationship(lazy="joined", innerjoin=True)
    producto: Mapped[Producto] = relationship(lazy="joined", innerjoin=True)
