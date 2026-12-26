"""
Cobros en línea de un pedido.

No confirma transacciones ni cambia el pedido: quien llama lo tiene bloqueado y decide qué hacer
con el resultado.
"""

import logging
from datetime import timedelta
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

# Una captura que no contestó puede llegar a cobrarse un poco después
EN_VUELO = timedelta(minutes=10)
# Una orden que PayPal no encuentra: si es reciente caducó sin cobrarse; si es vieja, no se sabe
RECIENTE = timedelta(days=1)
SIN_COBRAR = (Situacion.sin_cobrar, Situacion.no_existe)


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


def abrir_orden(
    db: Session, id_pedido: int, referencia: str, monto: Decimal, moneda: str, intento: int
) -> Pago:
    try:
        orden = _pasarela().crear_orden(referencia, monto, moneda, f"orden-{referencia}-{intento}")
    except PasarelaNoDisponible as error:
        log.exception("No se pudo crear la orden del pedido %s", referencia)
        raise ServicioNoDisponible(SIN_PAYPAL) from error
    pago = anotar(db, id_pedido, MetodoPago.paypal, EstadoPago.creado, monto, moneda)
    pago.orden = orden
    return pago


def capturar(pago: Pago, total: Decimal, moneda: str) -> EstadoPago:
    """
    Cobra la orden. Repetirlo tras un corte es inocuo: PayPal devuelve el cobro que ya hizo.

    También cuando falla deja anotado en el pago lo que se sabe: quien llama tiene que guardarlo.
    """
    # Tras un rechazo cambia `actualizado`: con la misma clave PayPal repetiría la negativa
    clave = f"captura-{pago.orden}-{pago.actualizado.timestamp():.3f}"
    try:
        cobro = _pasarela().capturar(pago.orden or "", clave)
        if cobro.situacion == Situacion.no_existe and not _pudo_cobrarse(pago):
            raise CobroRechazado("PayPal ya no tiene la orden", orden_cerrada=True)
        if cobro.situacion in SIN_COBRAR:
            raise PasarelaNoDisponible("PayPal aceptó la captura y no dice en qué quedó")
    except CobroRechazado as error:
        _anotar_rechazo(pago, cerrada=error.orden_cerrada)
        raise PagoRechazado(RECHAZADO, motivo="otra_orden" if error.orden_cerrada else "rechazado") from error
    except PasarelaNoDisponible as error:
        log.exception("No se pudo capturar la orden %s", pago.orden)
        pago.sin_respuesta = ahora()
        raise ServicioNoDisponible(NO_RESPONDE) from error
    return _aplicar(pago, cobro, total, moneda)


def _pudo_cobrarse(pago: Pago) -> bool:
    """Se pidió cobrarla y no consta un no: que PayPal ya no la encuentre no lo es."""
    return pago.captura is not None or pago.sin_respuesta is not None


def _anotar_rechazo(pago: Pago, *, cerrada: bool) -> None:
    pago.sin_respuesta, pago.actualizado = None, ahora()
    if cerrada:
        pago.estado = EstadoPago.anulado


def comprobar(pago: Pago, total: Decimal, moneda: str) -> EstadoPago:
    """
    Pregunta cómo está una orden, sin cobrarla.

    `creado` y `anulado` son que seguro que no se ha cobrado; `anulado`, que además estaba en revisión
    y para pagar hace falta otra. `PasarelaNoDisponible` si no se puede saber: no hay respuesta, o se
    pidió cobrarla hace tan poco que PayPal todavía puede estar en ello.
    """
    disponible = pasarela()
    if disponible is None:
        raise PasarelaNoDisponible("La tienda ya no tiene PayPal configurado")
    try:
        cobro = disponible.consultar(pago.orden or "")
    except CobroRechazado:
        return _descartar(pago)
    if cobro.situacion not in SIN_COBRAR:
        return _aplicar(pago, cobro, total, moneda)
    if pago.sin_respuesta and ahora() - pago.sin_respuesta < EN_VUELO:
        raise PasarelaNoDisponible("La captura puede seguir en curso")
    if cobro.situacion == Situacion.no_existe:
        if _pudo_cobrarse(pago):
            raise PasarelaNoDisponible("PayPal no encuentra una orden que se pidió cobrar")
        if ahora() - pago.creado > RECIENTE:
            return EstadoPago(pago.estado)
    return _descartar(pago)


def _descartar(pago: Pago) -> EstadoPago:
    if pago.estado == EstadoPago.en_revision:
        pago.estado, pago.actualizado = EstadoPago.anulado, ahora()
    return EstadoPago(pago.estado)


def _aplicar(pago: Pago, cobro: Cobro, total: Decimal, moneda: str) -> EstadoPago:
    cuadra = cobro.monto == total and cobro.moneda == moneda
    if not cuadra:
        log.error(
            "La orden %s cobró %s %s y se esperaba %s %s",
            pago.orden,
            cobro.monto,
            cobro.moneda,
            total,
            moneda,
        )
    cobrado = cobro.situacion == Situacion.cobrado and cuadra
    pago.estado = EstadoPago.cobrado if cobrado else EstadoPago.en_revision
    pago.captura, pago.sin_respuesta, pago.actualizado = cobro.captura, None, ahora()
    pago.monto, pago.moneda = cobro.monto or pago.monto, cobro.moneda or pago.moneda
    return EstadoPago(pago.estado)
