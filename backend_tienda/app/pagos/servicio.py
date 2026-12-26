"""
Cobros en línea de un pedido.

No confirma transacciones ni cambia el pedido: quien llama lo tiene bloqueado y decide qué hacer
con el resultado.
"""

import logging
from decimal import Decimal
from functools import cache

from sqlalchemy.orm import Session

from ..nucleo.ajustes import ajustes
from ..nucleo.errores import PagoRechazado, ServicioNoDisponible
from ..nucleo.reloj import ahora
from . import monedas
from .modelos import EstadoPago, MetodoPago, Pago
from .pasarela import Cobro, CobroRechazado, Pasarela, PasarelaNoDisponible, Situacion
from .paypal import PayPal
from .simulado import PayPalSimulado

log = logging.getLogger(__name__)

SIN_PAYPAL = "Ahora mismo no se puede pagar con PayPal. Elige otra forma de pago o inténtalo más tarde."
NO_RESPONDE = "PayPal no responde. No cierres esta página y vuelve a intentarlo en un momento."
RECHAZADO = "PayPal no ha aceptado el pago y no se te ha cobrado nada. Prueba con otra tarjeta o cuenta."


@cache
def pasarela() -> Pasarela | None:
    """None si la tienda no puede cobrar en línea: sin credenciales, o en una moneda que PayPal no admite."""
    conf = ajustes()
    if conf.moneda not in monedas.DE_PAYPAL:
        return None
    if conf.paypal_client_id and conf.paypal_client_secret:
        return PayPal()
    return PayPalSimulado() if conf.paypal_simulado else None


def es_simulada() -> bool:
    return isinstance(pasarela(), PayPalSimulado)


def _pasarela() -> Pasarela:
    disponible = pasarela()
    if disponible is None:
        raise ServicioNoDisponible(SIN_PAYPAL)
    return disponible


def anotar(
    db: Session, id_pedido: int, metodo: MetodoPago, estado: EstadoPago, monto: Decimal, moneda: str
) -> Pago:
    momento = ahora()
    pago = Pago(
        id_pedido=id_pedido,
        metodo=metodo,
        estado=estado,
        monto=monto,
        moneda=moneda,
        creado=momento,
        actualizado=momento,
    )
    db.add(pago)
    return pago


def abrir_orden(db: Session, id_pedido: int, referencia: str, monto: Decimal, moneda: str) -> Pago:
    try:
        orden = _pasarela().crear_orden(referencia, monto, moneda)
    except PasarelaNoDisponible as error:
        log.exception("No se pudo crear la orden del pedido %s", referencia)
        raise ServicioNoDisponible(SIN_PAYPAL) from error
    pago = anotar(db, id_pedido, MetodoPago.paypal, EstadoPago.creado, monto, moneda)
    pago.orden = orden
    return pago


def capturar(pago: Pago) -> EstadoPago:
    """Cobra la orden. Repetirlo es inocuo: PayPal devuelve el cobro que ya hizo."""
    try:
        cobro = _pasarela().capturar(pago.orden or "")
    except CobroRechazado as error:
        raise PagoRechazado(RECHAZADO) from error
    except PasarelaNoDisponible as error:
        log.exception("No se pudo capturar la orden %s", pago.orden)
        raise ServicioNoDisponible(NO_RESPONDE) from error
    return _aplicar(pago, cobro)


def comprobar(pago: Pago) -> EstadoPago:
    """Pregunta cómo está una orden sin cobrarla. `PasarelaNoDisponible` si no hay respuesta."""
    disponible = pasarela()
    if disponible is None:
        raise PasarelaNoDisponible("La tienda ya no tiene PayPal configurado")
    try:
        return _aplicar(pago, disponible.consultar(pago.orden or ""))
    except CobroRechazado:
        return EstadoPago(pago.estado)


def _aplicar(pago: Pago, cobro: Cobro) -> EstadoPago:
    if cobro.situacion == Situacion.sin_cobrar:
        return EstadoPago(pago.estado)
    pago.captura, pago.actualizado = cobro.captura, ahora()
    cuadra = cobro.monto == pago.monto and cobro.moneda == pago.moneda
    if not cuadra:
        log.error(
            "La orden %s cobró %s %s y se esperaba %s %s",
            pago.orden,
            cobro.monto,
            cobro.moneda,
            pago.monto,
            pago.moneda,
        )
    cobrado = cobro.situacion == Situacion.cobrado and cuadra
    pago.estado = EstadoPago.cobrado if cobrado else EstadoPago.en_revision
    return EstadoPago(pago.estado)
