from sqlalchemy.orm import Session

from ..clientes.modelos import Cliente
from ..nucleo.errores import NoEncontrado, SinPermiso
from ..nucleo.reloj import ahora
from ..usuarios.identidad import Identidad
from .esquemas import PedidoCreate
from .modelos import EstadoPedido, Pedido


def exigir_abierto(pedido: Pedido, quien: Identidad) -> None:
    """El cliente solo toca un pedido mientras no está pagado ni tiene un pago en revisión."""
    if not quien.es_admin and (pedido.estado != EstadoPedido.pendiente or pedido.paypal_order_id):
        raise SinPermiso("El pedido ya no admite cambios")


def _exigir_cliente(db: Session, id_cliente: int) -> None:
    if db.get(Cliente, id_cliente) is None:
        raise NoEncontrado(f"Cliente con ID {id_cliente} no encontrado")


def crear(db: Session, datos: PedidoCreate, quien: Identidad) -> Pedido:
    _exigir_cliente(db, datos.id_cliente)
    pedido = Pedido(**datos.model_dump(), fecha_pedido=ahora())
    if not quien.es_admin:
        pedido.estado = EstadoPedido.pendiente
    db.add(pedido)
    db.commit()
    return pedido


def actualizar(db: Session, pedido: Pedido, datos: PedidoCreate, quien: Identidad) -> Pedido:
    if datos.id_cliente != pedido.id_cliente:
        if not quien.es_admin:
            raise SinPermiso("No puedes mover un pedido a otro cliente")
        _exigir_cliente(db, datos.id_cliente)
    exigir_abierto(pedido, quien)

    pedido.id_cliente = datos.id_cliente
    pedido.direccion_envio = datos.direccion_envio
    pedido.metodo_pago = datos.metodo_pago or pedido.metodo_pago
    if quien.es_admin:
        pedido.estado = datos.estado or EstadoPedido.pendiente
    db.commit()
    return pedido
