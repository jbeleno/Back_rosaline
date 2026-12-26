"""Cuándo se puede entregar un pedido, contando los que ya hay para cada franja."""

from datetime import date, time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..agenda import servicio as agenda
from ..agenda.calendario import Dia, Hueco, dias_abiertos, ultimo_dia
from ..nucleo.errores import Conflicto
from ..nucleo.reloj import ahora_en_la_tienda, hoy_en_la_tienda
from .modelos import EstadoPedido, Pedido

SIN_HUECO = "Esa hora ya no está disponible. Elige otra."


def _ocupacion(db: Session) -> dict[Hueco, int]:
    hoy = hoy_en_la_tienda()
    filas = db.execute(
        select(Pedido.entrega_fecha, Pedido.entrega_desde, func.count())
        .where(Pedido.entrega_fecha.between(hoy, ultimo_dia(hoy)), Pedido.estado != EstadoPedido.cancelado)
        .group_by(Pedido.entrega_fecha, Pedido.entrega_desde)
    )
    return {(fecha, desde): pedidos for fecha, desde, pedidos in filas if fecha and desde}


def disponibilidad(db: Session, dias_antelacion: int) -> list[Dia]:
    cierres = {cierre.fecha for cierre in agenda.cierres(db)}
    return dias_abiertos(ahora_en_la_tienda(), dias_antelacion, cierres, _ocupacion(db))


def reservar_hueco(db: Session, fecha: date, desde: time, dias_antelacion: int) -> time:
    """Comprueba la franja y devuelve cuándo acaba. Los pedidos de una misma franja pasan de uno en uno."""
    hueco = f"{fecha.isoformat()} {desde.isoformat()}"
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(hueco, 0))))
    for dia in disponibilidad(db, dias_antelacion):
        for franja in dia.franjas if dia.fecha == fecha else []:
            if franja.desde == desde and franja.disponible:
                return franja.hasta
    raise Conflicto(SIN_HUECO, motivo="entrega")
