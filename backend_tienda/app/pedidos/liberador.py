"""
Cancela los pedidos que nadie pagó a tiempo y devuelve lo que tenían reservado.

La API lo hace sola cada `REVISAR_RESERVAS_SEGUNDOS`; `python -m app.pedidos.liberador` da una
pasada suelta. Puede haber varios a la vez: cada uno salta los pedidos que otro tenga cogidos.
"""

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..nucleo.ajustes import ajustes
from ..nucleo.base_datos import SessionLocal
from ..nucleo.reloj import ahora
from ..pagos.modelos import EstadoPago
from ..pagos.pasarela import PasarelaNoDisponible
from ..usuarios import intentos
from . import cobro, correos, estados
from .modelos import EstadoPedido, Pedido

log = logging.getLogger(__name__)

NOTA = "No se pagó a tiempo"
REINTENTO = timedelta(minutes=5)
# Una orden de PayPal sin cobrar caduca a las tres horas: pasado el doble, seguir preguntando no sirve
SIN_ESPERANZA = timedelta(hours=6)


def _siguiente(db: Session) -> Pedido | None:
    return db.scalar(
        select(Pedido)
        .where(Pedido.reserva_expira <= ahora(), Pedido.estado == EstadoPedido.pendiente)
        .order_by(Pedido.reserva_expira)
        .limit(1)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    )


def _resolver(db: Session, pedido: Pedido) -> None:
    try:
        resultado = cobro.comprobar(db, pedido)
    except PasarelaNoDisponible as error:
        if ahora() - pedido.fecha_pedido < SIN_ESPERANZA:
            log.warning("El pedido %s se revisará más tarde: %s", pedido.codigo, error)
            pedido.reserva_expira = ahora() + REINTENTO
        else:
            log.error(
                "No hay forma de saber si PayPal cobró el pedido %s: que lo mire la tienda", pedido.codigo
            )
            cobro.dejar_en_revision(pedido)
        return
    if resultado in (EstadoPago.cobrado, EstadoPago.en_revision):
        log.warning("El pedido %s estaba cobrado y sin apuntar", pedido.codigo)
    else:
        estados.cancelar(db, pedido, nota=NOTA)


def _revisar(db: Session, pedido: Pedido) -> None:
    codigo = pedido.codigo
    try:
        _resolver(db, pedido)
        db.commit()
    except Exception:
        # Un pedido que falla se aparta un rato: detrás esperan los demás
        log.exception("No se pudo revisar el pedido %s", codigo)
        db.rollback()
        db.execute(
            update(Pedido)
            .where(Pedido.codigo == codigo, Pedido.reserva_expira.is_not(None))
            .values(reserva_expira=ahora() + REINTENTO)
        )
        db.commit()
        return
    if pedido.estado == EstadoPedido.confirmado and (mensaje := correos.de_estado(pedido)):
        db.commit()
        correos.enviar(mensaje)


def liberar_vencidas(db: Session) -> int:
    revisados = 0
    while pedido := _siguiente(db):
        _revisar(db, pedido)
        revisados += 1
    return revisados


def _pasada() -> None:
    with SessionLocal() as db:
        db.info["endpoint"] = "liberador de reservas"
        if revisados := liberar_vencidas(db):
            log.info("Reservas vencidas revisadas: %s", revisados)
        intentos.limpiar(db)


async def vigilar() -> None:
    while True:
        await asyncio.sleep(ajustes().revisar_reservas_segundos)
        try:
            await asyncio.to_thread(_pasada)
        except Exception:
            log.exception("No se pudieron revisar las reservas")


if __name__ == "__main__":
    _pasada()
