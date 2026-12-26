from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..nucleo.errores import Conflicto, ErrorDeNegocio
from ..pedidos import consultas as pedidos
from ..pedidos.modelos import EstadoPedido, Pedido
from ..usuarios.identidad import Identidad
from . import paypal

ORDEN_YA_USADA = "Esa orden de PayPal ya se usó en otro pedido"


def _orden_de_otro_pedido(db: Session, id_orden: str, id_pedido: int) -> bool:
    otro = select(Pedido.id_pedido).where(Pedido.paypal_order_id == id_orden, Pedido.id_pedido != id_pedido)
    return db.scalar(otro) is not None


def pagar(db: Session, id_pedido: int, id_orden: str, quien: Identidad) -> Pedido:
    """Comprueba el pago en PayPal. Si no se puede, el pedido sigue pendiente con la orden anotada."""
    pedido = pedidos.obtener(db, id_pedido)
    quien.exigir_propiedad(pedido.cliente.id_usuario, "Solo puedes pagar tus propios pedidos")
    if pedido.estado != EstadoPedido.pendiente:
        raise ErrorDeNegocio("El pedido no está pendiente de pago")
    if not quien.es_admin and pedido.paypal_order_id not in (None, id_orden):
        raise Conflicto("El pedido ya tiene un pago en revisión")
    total = pedidos.total(db, id_pedido)
    if total <= 0:
        raise ErrorDeNegocio("El pedido no tiene productos")
    if _orden_de_otro_pedido(db, id_orden, id_pedido):
        raise Conflicto(ORDEN_YA_USADA)

    if paypal.configurado():
        try:
            if not paypal.verificar_orden(id_orden, total):
                raise ErrorDeNegocio("El pago no corresponde a este pedido")
            pedido.estado = EstadoPedido.pago_confirmado
        except paypal.PayPalNoDisponible:
            pass

    pedido.paypal_order_id = id_orden
    try:
        db.commit()
    except IntegrityError as error:
        raise Conflicto(ORDEN_YA_USADA) from error
    return pedido
