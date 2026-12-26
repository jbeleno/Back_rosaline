"""Cobrar en línea un pedido que está esperando el pago."""

from datetime import timedelta

from sqlalchemy.orm import Session

from ..nucleo.ajustes import ajustes
from ..nucleo.errores import Conflicto, PagoRechazado, ServicioNoDisponible
from ..nucleo.reloj import ahora
from ..pagos import servicio as pagos
from ..pagos.modelos import EstadoPago, MetodoPago, Pago
from ..pagos.pasarela import PasarelaNoDisponible
from . import consultas, estados
from .modelos import EstadoPedido, Pedido

NO_SE_SABE = "PayPal todavía no nos ha dicho si cobró este pedido. Inténtalo dentro de unos minutos."
CANCELADO = "Este pedido está cancelado porque no llegó a pagarse. No se te ha cobrado nada."
CANCELADO_Y_COBRADO = "Este pedido está cancelado. Si PayPal llegó a cobrarte, te lo devolvemos."
NO_COBRADO = "PayPal no tiene cobrado este pedido. Acéptalo sin pagar o cancélalo; si no, se cancelará solo."


def _orden_abierta(pedido: Pedido) -> Pago | None:
    return next((pago for pago in pedido.pagos if pago.estado == EstadoPago.creado and pago.orden), None)


def _orden_por_aclarar(pedido: Pedido) -> Pago | None:
    """La que se puede haber cobrado sin que aquí conste."""
    if pedido.estado != EstadoPedido.pendiente:
        return None
    dudosos = (EstadoPago.creado, EstadoPago.en_revision)
    return next((pago for pago in pedido.pagos if pago.estado in dudosos and pago.orden), None)


def _exigir_por_pagar(pedido: Pedido) -> None:
    if pedido.estado == EstadoPedido.cancelado:
        sin_cobrar = all(pago.estado in (EstadoPago.creado, EstadoPago.anulado) for pago in pedido.pagos)
        raise Conflicto(CANCELADO if sin_cobrar else CANCELADO_Y_COBRADO, motivo="cancelado")
    if pedido.estado != EstadoPedido.pendiente or pedido.metodo_pago != MetodoPago.paypal:
        raise Conflicto("Este pedido ya no está pendiente de pago", motivo="pagado")
    if pedido.reserva_expira is None:
        raise Conflicto(
            "Estamos comprobando tu pago. No hace falta que pagues otra vez.", motivo="en_revision"
        )


def abrir_orden(db: Session, codigo: str) -> str:
    """La orden de PayPal del pedido. Pedirla otra vez devuelve la misma mientras se pueda pagar."""
    pedido = consultas.bloquear(db, codigo, esperar=False)
    _exigir_por_pagar(pedido)
    pago = _orden_abierta(pedido)
    if pago is None:
        pago = pagos.abrir_orden(
            db, pedido.id_pedido, pedido.codigo, pedido.total, pedido.moneda, intento=len(pedido.pagos) + 1
        )
    db.commit()
    return pago.orden or ""


def capturar(db: Session, codigo: str) -> tuple[Pedido, bool]:
    """
    Cobra y confirma; también dice si se ha cobrado ahora o ya lo estaba.

    El pedido sigue bloqueado mientras PayPal responde, así que ni una segunda captura ni el
    liberador de reservas pueden colarse en medio.
    """
    pedido = consultas.bloquear(db, codigo, esperar=False)
    if pedido.pagado and pedido.estado != EstadoPedido.cancelado:
        return pedido, False
    _exigir_por_pagar(pedido)
    pago = _orden_abierta(pedido)
    if pago is None:
        raise Conflicto("Todavía no has empezado el pago")
    try:
        resultado = pagos.capturar(pago, pedido.total, pedido.moneda)
    except (PagoRechazado, ServicioNoDisponible):
        db.commit()
        raise
    _reflejar(db, pedido, resultado)
    db.commit()
    return pedido, True


def _reflejar(db: Session, pedido: Pedido, resultado: EstadoPago) -> None:
    if resultado == EstadoPago.cobrado:
        estados.anotar(db, pedido, EstadoPedido.confirmado, None, None)
    elif resultado == EstadoPago.en_revision:
        # El dinero puede estar cobrado: ya no caduca solo, lo resuelve la tienda
        pedido.reserva_expira = None


def comprobar(db: Session, pedido: Pedido) -> EstadoPago | None:
    """
    Le pregunta a PayPal por un pedido que se iba a cancelar, y si lo había cobrado lo confirma.

    Cubre un corte entre el cobro y el momento de apuntarlo. None si no llegó a haber orden, y
    `PasarelaNoDisponible` si no se sabe.
    """
    pago = _orden_por_aclarar(pedido)
    if pago is None:
        return None
    resultado = pagos.comprobar(pago, pedido.total, pedido.moneda)
    _reflejar(db, pedido, resultado)
    return resultado


def cancelar(db: Session, codigo: str, id_usuario: int | None) -> tuple[Pedido, bool]:
    """
    Lo cancela quien compró, mientras no esté pagado ni en preparación. También dice si hay que avisar.

    Si resulta que PayPal ya lo había cobrado, no se cancela: sigue adelante.
    """
    pedido = consultas.bloquear(db, codigo, esperar=False)
    if pedido.estado == EstadoPedido.cancelado:
        return pedido, False
    if not pedido.cancelable:
        raise Conflicto("Este pedido ya está en marcha. Llámanos para cancelarlo.")
    sin_pagar = pedido.estado == EstadoPedido.pendiente
    try:
        cobrado = comprobar(db, pedido) == EstadoPago.cobrado
    except PasarelaNoDisponible as error:
        raise ServicioNoDisponible(NO_SE_SABE) from error
    if not cobrado:
        estados.cancelar(db, pedido, id_usuario)
    db.commit()
    return pedido, cobrado or not sin_pagar


def aclarar(db: Session, pedido: Pedido, nuevo: EstadoPedido) -> None:
    """
    Antes de que la tienda decida sobre un pedido sin pagar: ¿qué dice PayPal?

    Si ya estaba en revisión y PayPal no lo aclara, vale lo que diga la tienda: lo ha mirado allí.
    """
    pago = _orden_por_aclarar(pedido)
    if pago is None:
        return
    en_revision = pago.estado == EstadoPago.en_revision
    try:
        resultado = pagos.comprobar(pago, pedido.total, pedido.moneda)
    except PasarelaNoDisponible as error:
        if en_revision:
            return
        raise ServicioNoDisponible(NO_SE_SABE) from error
    if resultado == EstadoPago.en_revision and not en_revision:
        pedido.reserva_expira = None
        db.commit()
        raise Conflicto("PayPal tiene este pago retenido o no cuadra. Míralo allí antes de decidir.")
    if resultado == EstadoPago.anulado and nuevo != EstadoPedido.cancelado:
        # Vuelve a estar por pagar, con su plazo
        pedido.reserva_expira = ahora() + timedelta(minutes=ajustes().reserva_minutos)
        db.commit()
        raise Conflicto(NO_COBRADO)


def dejar_en_revision(pedido: Pedido) -> None:
    pago = _orden_abierta(pedido)
    if pago:
        pago.estado, pago.actualizado = EstadoPago.en_revision, ahora()
    pedido.reserva_expira = None
