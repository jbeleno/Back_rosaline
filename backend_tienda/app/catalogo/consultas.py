from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..nucleo.errores import NoEncontrado
from ..nucleo.paginacion import Paginacion
from .modelos import Categoria, Producto


def categoria(db: Session, id_categoria: int) -> Categoria:
    encontrada = db.get(Categoria, id_categoria)
    if encontrada is None:
        raise NoEncontrado("Categoría no encontrada")
    return encontrada


def categorias(db: Session, pagina: Paginacion) -> Sequence[Categoria]:
    return db.scalars(pagina.aplicar(select(Categoria).order_by(Categoria.id_categoria))).all()


def producto(db: Session, id_producto: int) -> Producto:
    encontrado = db.get(Producto, id_producto)
    if encontrado is None:
        raise NoEncontrado("Producto no encontrado")
    return encontrado


def productos(db: Session, pagina: Paginacion) -> Sequence[Producto]:
    return db.scalars(pagina.aplicar(select(Producto).order_by(Producto.id_producto))).all()


def productos_de_categoria(db: Session, id_categoria: int) -> Sequence[Producto]:
    return db.scalars(
        select(Producto).where(Producto.id_categoria == id_categoria).order_by(Producto.id_producto)
    ).all()
