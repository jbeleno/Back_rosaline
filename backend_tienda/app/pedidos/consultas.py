from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..catalogo.modelos import Producto
from ..nucleo.errores import NoEncontrado
from ..nucleo.paginacion import Paginacion
from ..usuarios.identidad import Identidad
from .modelos import DetallePedido, Pedido


def obtener(db: Session, id_pedido: int) -> Pedido:
    pedido = db.get(Pedido, id_pedido)
    if pedido is None:
        raise NoEncontrado("Pedido no encontrado")
    return pedido


def linea(db: Session, id_detalle: int) -> DetallePedido:
    encontrada = db.get(DetallePedido, id_detalle)
    if encontrada is None:
        raise NoEncontrado("Detalle de pedido no encontrado")
    return encontrada


def exigir_propio(db: Session, id_pedido: int, quien: Identidad, detalle: str) -> None:
    if not quien.es_admin:
        quien.exigir_propiedad(obtener(db, id_pedido).cliente.id_usuario, detalle)


def listar(
    db: Session, pagina: Paginacion | None = None, id_cliente: int | None = None, estado: str | None = None
) -> Sequence[Pedido]:
    consulta = select(Pedido).order_by(Pedido.id_pedido)
    if id_cliente is not None:
        consulta = consulta.where(Pedido.id_cliente == id_cliente)
    if estado is not None:
        consulta = consulta.where(Pedido.estado == estado)
    return db.scalars(pagina.aplicar(consulta) if pagina else consulta).all()


def lineas(
    db: Session, pagina: Paginacion, id_cliente: int | None = None, id_pedido: int | None = None
) -> Sequence[DetallePedido]:
    consulta = select(DetallePedido).order_by(DetallePedido.id_detalle)
    if id_cliente is not None:
        consulta = consulta.join(Pedido).where(Pedido.id_cliente == id_cliente)
    if id_pedido is not None:
        consulta = consulta.where(DetallePedido.id_pedido == id_pedido)
    return db.scalars(pagina.aplicar(consulta)).all()


def productos(db: Session, id_pedido: int) -> Sequence[Producto]:
    return db.scalars(
        select(Producto)
        .join(DetallePedido, DetallePedido.id_producto == Producto.id_producto)
        .where(DetallePedido.id_pedido == id_pedido)
        .order_by(DetallePedido.id_detalle)
    ).all()


def total(db: Session, id_pedido: int) -> Decimal:
    suma = db.scalar(select(func.sum(DetallePedido.subtotal)).where(DetallePedido.id_pedido == id_pedido))
    return suma or Decimal("0")
