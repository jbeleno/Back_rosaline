from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..catalogo.modelos import Producto
from ..nucleo.errores import NoEncontrado
from ..nucleo.paginacion import Paginacion
from ..usuarios.identidad import Identidad
from .modelos import Carrito, DetalleCarrito


def obtener(db: Session, id_carrito: int) -> Carrito:
    carrito = db.get(Carrito, id_carrito)
    if carrito is None:
        raise NoEncontrado("Carrito no encontrado")
    return carrito


def linea(db: Session, id_detalle: int) -> DetalleCarrito:
    encontrada = db.get(DetalleCarrito, id_detalle)
    if encontrada is None:
        raise NoEncontrado("Detalle de carrito no encontrado")
    return encontrada


def exigir_propio(db: Session, id_carrito: int, quien: Identidad, detalle: str) -> None:
    if not quien.es_admin:
        quien.exigir_propiedad(obtener(db, id_carrito).cliente.id_usuario, detalle)


def listar(db: Session, pagina: Paginacion) -> Sequence[Carrito]:
    return db.scalars(pagina.aplicar(select(Carrito).order_by(Carrito.id_carrito))).all()


def de_cliente(db: Session, id_cliente: int) -> Sequence[Carrito]:
    return db.scalars(
        select(Carrito).where(Carrito.id_cliente == id_cliente).order_by(Carrito.id_carrito)
    ).all()


def lineas(
    db: Session, pagina: Paginacion, id_cliente: int | None = None, id_carrito: int | None = None
) -> Sequence[DetalleCarrito]:
    consulta = select(DetalleCarrito).order_by(DetalleCarrito.id_detalle_carrito)
    if id_cliente is not None:
        consulta = consulta.join(Carrito).where(Carrito.id_cliente == id_cliente)
    if id_carrito is not None:
        consulta = consulta.where(DetalleCarrito.id_carrito == id_carrito)
    return db.scalars(pagina.aplicar(consulta)).all()


def productos(db: Session, id_carrito: int) -> Sequence[Producto]:
    return db.scalars(
        select(Producto)
        .join(DetalleCarrito, DetalleCarrito.id_producto == Producto.id_producto)
        .where(DetalleCarrito.id_carrito == id_carrito)
        .order_by(DetalleCarrito.id_detalle_carrito)
    ).all()
