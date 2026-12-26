"""Cobrar en línea un pedido que está esperando el pago."""

from sqlalchemy.orm import Session

from ..nucleo.errores import Conflicto, ServicioNoDisponible
from ..pagos import servicio as pagos
from ..pagos.modelos import EstadoPago, MetodoPago, Pago
from ..pagos.pasarela import PasarelaNoDisponible
from . import consultas, estados
from .modelos import EstadoPedido, Pedido

CADUCADO = "Este pedido se canceló porque no llegó a pagarse a tiempo. No se te ha cobrado nada."


def _orden_abierta(pedido: Pedido) -> Pago | None:
    return next((pago for pago in pedido.pagos if pago.estado == EstadoPago.creado and pago.orden), None)


def _exigir_por_pagar(pedido: Pedido) -> None:
    if pedido.estado == EstadoPedido.cancelado:
        raise Conflicto(CADUCADO, motivo="cancelado")
    if pedido.estado != EstadoPedido.pendiente or pedido.metodo_pago != MetodoPago.paypal:
        raise Conflicto("Este pedido ya no está pendiente de pago", motivo="pagado")
    if pedido.reserva_expira is None:
        raise Conflicto(
            "Estamos comprobando tu pago. No hace falta que pagues otra vez.", motivo="en_revision"
        )


def abrir_orden(db: Session, codigo: str) -> str:
    """La orden de PayPal del pedido. Pedirla otra vez devuelve la misma."""
    pedido = consultas.bloquear(db, codigo)
    _exigir_por_pagar(pedido)
    pago = _orden_abierta(pedido)
    if pago is None:
        pago = pagos.abrir_orden(db, pedido.id_pedido, pedido.codigo, pedido.total, pedido.moneda)
    db.commit()
    return pago.orden or ""


def capturar(db: Session, codigo: str) -> tuple[Pedido, bool]:
    """
    Cobra y confirma; también dice si se ha cobrado ahora o ya lo estaba.

    El pedido sigue bloqueado mientras PayPal responde, así que ni una segunda captura ni el
    liberador de reservas pueden colarse en medio.
    """
    pedido = consultas.bloquear(db, codigo)
    if pedido.pagado and pedido.estado != EstadoPedido.cancelado:
        return pedido, False
    _exigir_por_pagar(pedido)
    pago = _orden_abierta(pedido)
    if pago is None:
        raise Conflicto("Todavía no has empezado el pago")
    resultado = pagos.capturar(pago)
    if resultado == EstadoPago.creado:
        raise ServicioNoDisponible(pagos.NO_RESPONDE)
    _reflejar(db, pedido, resultado)
    db.commit()
    return pedido, True


def _reflejar(db: Session, pedido: Pedido, resultado: EstadoPago) -> None:
    if resultado == EstadoPago.cobrado:
        estados.confirmar(db, pedido)
    elif resultado == EstadoPago.en_revision:
        # El dinero puede estar cobrado: ya no caduca solo, lo resuelve la tienda
        pedido.reserva_expira = None


def comprobar(db: Session, pedido: Pedido) -> bool:
    """
    True si el pedido no se puede cancelar porque resulta que PayPal sí lo cobró.

    Cubre un corte entre el cobro y el momento de apuntarlo.
    """
    pago = _orden_abierta(pedido)
    if pago is None:
        return False
    resultado = pagos.comprobar(pago)
    _reflejar(db, pedido, resultado)
    return resultado != EstadoPago.creado


def cancelar(db: Session, codigo: str, id_usuario: int | None) -> Pedido:
    """Lo cancela quien compró, mientras no esté pagado ni en preparación."""
    pedido = consultas.bloquear(db, codigo)
    if pedido.estado == EstadoPedido.cancelado:
        return pedido
    if not pedido.cancelable:
        raise Conflicto("Este pedido ya está en marcha. Llámanos para cancelarlo.")
    try:
        cobrado = comprobar(db, pedido)
    except PasarelaNoDisponible as error:
        raise ServicioNoDisponible("PayPal no responde. Inténtalo de nuevo en un momento.") from error
    if not cobrado:
        estados.cancelar(db, pedido, id_usuario)
    db.commit()
    if cobrado:
        raise Conflicto("PayPal ya cobró este pedido, así que sigue adelante.", motivo="pagado")
    return pedido
