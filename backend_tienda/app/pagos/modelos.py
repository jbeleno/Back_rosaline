from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from ..nucleo.base_datos import Base, uno_de


class MetodoPago(StrEnum):
    paypal = "paypal"
    efectivo = "efectivo"
    tarjeta = "tarjeta"


class EstadoPago(StrEnum):
    creado = "creado"
    """La orden existe en PayPal y todavía no se ha cobrado."""
    en_revision = "en_revision"
    """PayPal lo retiene, o hay que mirarlo a mano."""
    cobrado = "cobrado"
    anulado = "anulado"
    devuelto = "devuelto"
    """La tienda devolvió el dinero en PayPal, o vio que no se había cobrado, y lo ha apuntado."""


class Pago(Base):
    __tablename__ = "pagos"
    __table_args__ = (
        CheckConstraint(uno_de("metodo", MetodoPago), name="check_pago_metodo"),
        CheckConstraint(uno_de("estado", EstadoPago), name="check_pago_estado"),
        CheckConstraint("monto >= 0", name="check_pago_monto"),
        UniqueConstraint("orden", name="uq_pagos_orden"),
        UniqueConstraint("captura", name="uq_pagos_captura"),
        # La base no admite cobrar dos veces el mismo pedido
        Index(
            "uq_pagos_cobrado_por_pedido",
            "id_pedido",
            unique=True,
            postgresql_where=text("estado = 'cobrado'"),
        ),
        Index("ix_pagos_id_pedido", "id_pedido"),
    )

    id_pago: Mapped[int] = mapped_column(primary_key=True)
    id_pedido: Mapped[int] = mapped_column(ForeignKey("pedidos.id_pedido", ondelete="RESTRICT"))
    metodo: Mapped[str] = mapped_column(String(10))
    estado: Mapped[str] = mapped_column(String(15))
    monto: Mapped[Decimal]
    moneda: Mapped[str] = mapped_column(String(3))
    # Identificadores de PayPal
    orden: Mapped[str | None] = mapped_column(String(64))
    captura: Mapped[str | None] = mapped_column(String(64))
    # Cuándo se pidió cobrar sin saber en qué quedó
    sin_respuesta: Mapped[datetime | None]
    creado: Mapped[datetime]
    actualizado: Mapped[datetime]
