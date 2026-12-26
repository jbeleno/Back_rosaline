"""La vida de un pedido: de qué estado a cuál puede pasar y qué arrastra cada cambio."""

from sqlalchemy.orm import Session

from ..carritos import servicio as carritos
from ..clientes.modelos import Cliente
from ..nucleo.errores import Conflicto
from ..nucleo.reloj import ahora
from ..pagos import servicio as pagos
from ..pagos.modelos import EstadoPago, MetodoPago
from . import existencias
from .modelos import CambioDeEstado, EstadoPedido, Modalidad, Pedido

E = EstadoPedido
SIGUIENTES: dict[EstadoPedido, set[EstadoPedido]] = {
    E.pendiente: {E.confirmado, E.cancelado},
    E.confirmado: {E.en_preparacion, E.listo, E.cancelado},
    E.en_preparacion: {E.confirmado, E.listo, E.cancelado},
    E.listo: {E.en_preparacion, E.en_camino, E.entregado, E.cancelado},
    E.en_camino: {E.listo, E.entregado, E.cancelado},
    E.entregado: set(),
    E.cancelado: set(),
}


def anotar(
    db: Session, pedido: Pedido, estado: EstadoPedido, id_usuario: int | None, nota: str | None
) -> None:
    pedido.estado = estado
    if estado != EstadoPedido.pendiente:
        pedido.reserva_expira = None
    db.add(
        CambioDeEstado(
            id_pedido=pedido.id_pedido, estado=estado, fecha=ahora(), id_usuario=id_usuario, nota=nota
        )
    )


def confirmar(db: Session, pedido: Pedido, id_usuario: int | None = None, nota: str | None = None) -> None:
    anotar(db, pedido, EstadoPedido.confirmado, id_usuario, nota)
    cliente = db.get(Cliente, pedido.id_cliente) if pedido.id_cliente else None
    if cliente:
        carritos.vaciar(db, cliente.id_usuario)


def cancelar(db: Session, pedido: Pedido, id_usuario: int | None = None, nota: str | None = None) -> None:
    """Devuelve las existencias. Lo ya cobrado no se toca: queda señalado para devolverlo a mano."""
    existencias.devolver(db, pedido)
    for pago in pedido.pagos:
        if pago.estado == EstadoPago.creado:
            pago.estado, pago.actualizado = EstadoPago.anulado, ahora()
    anotar(db, pedido, EstadoPedido.cancelado, id_usuario, nota)


def apuntar_devolucion(pedido: Pedido) -> None:
    if not pedido.por_devolver:
        raise Conflicto("Este pedido no tiene nada que devolver")
    for pago in pedido.pagos:
        if pago.estado in (EstadoPago.cobrado, EstadoPago.en_revision):
            pago.estado, pago.actualizado = EstadoPago.devuelto, ahora()


def _entregar(db: Session, pedido: Pedido, id_usuario: int, nota: str | None) -> None:
    if not pedido.pagado:
        metodo = MetodoPago(pedido.metodo_pago)
        # Un pedido de PayPal que llega aquí sin cobrar lo paga quien lo recibe
        en_mano = MetodoPago.efectivo if metodo == MetodoPago.paypal else metodo
        pagos.anotar(db, pedido.id_pedido, en_mano, EstadoPago.cobrado, pedido.total, pedido.moneda)
    anotar(db, pedido, EstadoPedido.entregado, id_usuario, nota)


def cambiar(db: Session, pedido: Pedido, nuevo: EstadoPedido, id_usuario: int, nota: str | None) -> None:
    """Un cambio hecho por la tienda."""
    actual = EstadoPedido(pedido.estado)
    if nuevo not in SIGUIENTES[actual] or (
        nuevo == EstadoPedido.en_camino and pedido.modalidad != Modalidad.domicilio
    ):
        raise Conflicto(f"Un pedido «{_en_palabras(actual)}» no puede pasar a «{_en_palabras(nuevo)}»")

    if nuevo == EstadoPedido.cancelado:
        cancelar(db, pedido, id_usuario, nota)
    elif nuevo == EstadoPedido.entregado:
        _entregar(db, pedido, id_usuario, nota)
    elif actual == EstadoPedido.pendiente:
        for pago in pedido.pagos:
            if pago.estado == EstadoPago.en_revision:
                pago.estado, pago.actualizado = EstadoPago.cobrado, ahora()
        confirmar(db, pedido, id_usuario, nota)
    else:
        anotar(db, pedido, nuevo, id_usuario, nota)


def _en_palabras(estado: EstadoPedido) -> str:
    return estado.replace("en_preparacion", "en preparación").replace("_", " ")
