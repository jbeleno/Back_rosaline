"""El día de la pastelería: qué se entrega, a qué hora y qué hay que hornear."""

from collections import Counter
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..agenda.modelos import Cierre
from ..nucleo.ajustes import ajustes
from ..nucleo.reloj import hoy_en_la_tienda
from ..pagos.modelos import EstadoPago, Pago
from .consultas import CERRADOS
from .modelos import EstadoPedido, Pedido

SIN_HACER = (EstadoPedido.confirmado, EstadoPedido.en_preparacion)


def del_dia(db: Session, fecha: date) -> dict[str, Any]:
    pedidos = db.scalars(
        select(Pedido)
        .where(
            Pedido.entrega_fecha == fecha,
            Pedido.estado.not_in((EstadoPedido.pendiente, EstadoPedido.cancelado)),
        )
        .order_by(Pedido.entrega_desde, Pedido.id_pedido)
    ).all()
    por_cobrar = (pedido.total for pedido in pedidos if not pedido.pagado and pedido.estado not in CERRADOS)
    return {
        "fecha": fecha,
        "cerrado": db.get(Cierre, fecha) is not None,
        "pedidos": pedidos,
        "hornear": _hornear(pedidos),
        "por_cobrar": sum(por_cobrar, Decimal(0)),
        "moneda": ajustes().moneda,
        "atrasados": db.scalar(
            select(func.count()).where(
                Pedido.entrega_fecha < hoy_en_la_tienda(),
                Pedido.estado.not_in((*CERRADOS, EstadoPedido.pendiente)),
            )
        ),
        "por_revisar": db.scalar(select(func.count()).where(Pago.estado == EstadoPago.en_revision)),
    }


def _hornear(pedidos: Any) -> list[dict[str, Any]]:
    nombres: dict[int, str] = {}
    total: Counter[int] = Counter()
    faltan: Counter[int] = Counter()
    for pedido in pedidos:
        for linea in pedido.lineas:
            nombres[linea.id_producto] = linea.nombre
            total[linea.id_producto] += linea.cantidad
            faltan[linea.id_producto] += linea.cantidad if pedido.estado in SIN_HACER else 0
    return [
        {"id_producto": id_, "nombre": nombres[id_], "cantidad": cantidad, "faltan": faltan[id_]}
        for id_, cantidad in total.most_common()
    ]
