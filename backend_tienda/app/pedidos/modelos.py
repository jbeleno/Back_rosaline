from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, Computed, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..nucleo.base_datos import Base, uno_de
from ..pagos.modelos import EstadoPago, MetodoPago, Pago


class EstadoPedido(StrEnum):
    pendiente = "pendiente"
    """Esperando el pago en línea: sus existencias están reservadas hasta `reserva_expira`."""
    confirmado = "confirmado"
    en_preparacion = "en_preparacion"
    listo = "listo"
    en_camino = "en_camino"
    entregado = "entregado"
    cancelado = "cancelado"


class Modalidad(StrEnum):
    recogida = "recogida"
    domicilio = "domicilio"


class Atencion(StrEnum):
    """Lo que necesita que alguien de la tienda haga algo."""

    atrasados = "atrasados"
    por_revisar = "por_revisar"
    por_devolver = "por_devolver"


class Pedido(Base):
    """El contacto, la dirección y los precios son copias: el pedido no cambia si después cambia el perfil."""

    __tablename__ = "pedidos"
    __table_args__ = (
        CheckConstraint(uno_de("estado", EstadoPedido), name="check_pedido_estado"),
        CheckConstraint(uno_de("modalidad", Modalidad), name="check_pedido_modalidad"),
        CheckConstraint(uno_de("metodo_pago", MetodoPago), name="check_pedido_metodo_pago"),
        CheckConstraint("modalidad = 'recogida' OR direccion IS NOT NULL", name="check_pedido_direccion"),
        CheckConstraint("total = subtotal + costo_envio AND costo_envio >= 0", name="check_pedido_total"),
        CheckConstraint("reserva_expira IS NULL OR estado = 'pendiente'", name="check_pedido_reserva"),
        Index("ix_pedidos_cliente_fecha", "id_cliente", text("fecha_pedido DESC")),
        Index("ix_pedidos_correo", func.lower(text("correo"))),
        Index("ix_pedidos_fecha", text("fecha_pedido DESC"), text("id_pedido DESC")),
        Index("ix_pedidos_estado_fecha", "estado", text("fecha_pedido DESC")),
        Index("ix_pedidos_entrega", "entrega_fecha", "entrega_desde"),
        Index("ix_pedidos_reserva", "reserva_expira", postgresql_where=text("reserva_expira IS NOT NULL")),
    )

    id_pedido: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(12), unique=True)
    # La genera el navegador: enviar dos veces la misma compra devuelve el mismo pedido
    clave: Mapped[UUID | None] = mapped_column(unique=True)
    id_cliente: Mapped[int | None] = mapped_column(ForeignKey("clientes.id_cliente", ondelete="SET NULL"))
    estado: Mapped[str] = mapped_column(String(20), default=EstadoPedido.pendiente)
    fecha_pedido: Mapped[datetime]

    nombre: Mapped[str] = mapped_column(String(511))
    correo: Mapped[str | None] = mapped_column(String(255))
    telefono: Mapped[str | None] = mapped_column(String(20))
    nota: Mapped[str | None] = mapped_column(String(300))

    modalidad: Mapped[str] = mapped_column(String(10))
    direccion: Mapped[str | None] = mapped_column(String(500))
    indicaciones: Mapped[str | None] = mapped_column(String(255))
    # Hora de pared de la tienda. Los pedidos anteriores a los encargos no la tienen
    entrega_fecha: Mapped[date | None]
    entrega_desde: Mapped[time | None]
    entrega_hasta: Mapped[time | None]

    metodo_pago: Mapped[str] = mapped_column(String(10))
    moneda: Mapped[str] = mapped_column(String(3))
    subtotal: Mapped[Decimal]
    costo_envio: Mapped[Decimal] = mapped_column(default=Decimal("0"))
    total: Mapped[Decimal]
    reserva_expira: Mapped[datetime | None]

    lineas: Mapped[list["LineaPedido"]] = relationship(
        lazy="selectin", order_by="LineaPedido.id_linea", passive_deletes=True
    )
    pagos: Mapped[list[Pago]] = relationship(lazy="selectin", order_by=Pago.id_pago, passive_deletes=True)
    historial: Mapped[list["CambioDeEstado"]] = relationship(
        lazy="raise", order_by="CambioDeEstado.id_cambio", passive_deletes=True
    )

    @property
    def pagado(self) -> bool:
        return any(pago.estado == EstadoPago.cobrado for pago in self.pagos)

    @property
    def por_revisar(self) -> bool:
        """PayPal retuvo el pago, o no cuadra: alguien de la tienda tiene que mirarlo."""
        return self.estado == EstadoPedido.pendiente and any(
            pago.estado == EstadoPago.en_revision for pago in self.pagos
        )

    @property
    def por_devolver(self) -> bool:
        """Se canceló y PayPal cobró, o puede haber cobrado: la devolución se hace a mano."""
        return self.estado == EstadoPedido.cancelado and any(
            pago.metodo == MetodoPago.paypal and pago.estado in (EstadoPago.cobrado, EstadoPago.en_revision)
            for pago in self.pagos
        )

    @property
    def cancelable(self) -> bool:
        """Si quien compró puede cancelarlo sin llamar a la tienda."""
        return self.estado == EstadoPedido.pendiente or (
            self.estado == EstadoPedido.confirmado and not self.pagado
        )


class LineaPedido(Base):
    __tablename__ = "lineas_pedido"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="check_linea_pedido_cantidad"),
        CheckConstraint("precio_unitario > 0", name="check_linea_pedido_precio"),
        Index("ix_lineas_pedido_id_pedido", "id_pedido"),
        Index("ix_lineas_pedido_id_producto", "id_producto"),
    )

    id_linea: Mapped[int] = mapped_column(primary_key=True)
    id_pedido: Mapped[int] = mapped_column(ForeignKey("pedidos.id_pedido", ondelete="CASCADE"))
    id_producto: Mapped[int] = mapped_column(ForeignKey("productos.id_producto"))
    nombre: Mapped[str] = mapped_column(String(255))
    cantidad: Mapped[int]
    precio_unitario: Mapped[Decimal]
    subtotal: Mapped[Decimal] = mapped_column(Computed("cantidad * precio_unitario", persisted=True))
    # Si se descontó de las existencias, cancelar el pedido lo devuelve
    descuenta_existencias: Mapped[bool]


class CambioDeEstado(Base):
    __tablename__ = "historial_pedidos"
    __table_args__ = (Index("ix_historial_pedidos_id_pedido", "id_pedido"),)

    id_cambio: Mapped[int] = mapped_column(primary_key=True)
    id_pedido: Mapped[int] = mapped_column(ForeignKey("pedidos.id_pedido", ondelete="CASCADE"))
    estado: Mapped[str] = mapped_column(String(20))
    fecha: Mapped[datetime]
    # Vacío si fue el propio cliente o el sistema
    id_usuario: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id_usuario", ondelete="SET NULL"))
    nota: Mapped[str | None] = mapped_column(String(300))
