"""El día de la pastelería: qué se entrega, a qué hora y qué hay que hornear."""

from collections import Counter
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..agenda.modelos import Cierre
from ..nucleo.ajustes import ajustes
from .consultas import CERRADOS, que_pide
from .modelos import Atencion, EstadoPedido, Pedido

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
        **{str(cual): _cuantos(db, cual) for cual in Atencion},
    }


def _cuantos(db: Session, atencion: Atencion) -> int:
    return db.scalar(select(func.count()).select_from(Pedido).where(que_pide(atencion))) or 0


def _hornear(pedidos: Any) -> list[dict[str, Any]]:
    """Primero lo que más falta."""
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
        for id_, cantidad in sorted(total.items(), key=lambda par: (-faltan[par[0]], -par[1]))
    ]
