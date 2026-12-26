from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..nucleo.errores import NoEncontrado
from ..nucleo.paginacion import Paginacion
from .modelos import Categoria, Producto


def categoria(db: Session, id_categoria: int) -> Categoria:
    encontrada = db.get(Categoria, id_categoria)
    if encontrada is None:
        raise NoEncontrado("Esa categoría no existe")
    return encontrada


def categorias(db: Session, *, solo_activas: bool) -> Sequence[Categoria]:
    consulta = select(Categoria).order_by(Categoria.id_categoria)
    if solo_activas:
        consulta = consulta.where(Categoria.activa)
    return db.scalars(consulta).all()


def producto(db: Session, id_producto: int) -> Producto:
    encontrado = db.get(Producto, id_producto)
    if encontrado is None:
        raise NoEncontrado("Ese producto no existe")
    return encontrado


def en_venta(db: Session) -> Sequence[Producto]:
    """El catálogo entero: cabe en una respuesta y el navegador filtra sin volver a pedirlo."""
    return db.scalars(
        select(Producto)
        .join(Producto.categoria)
        .where(Producto.activo, Categoria.activa)
        .order_by(Producto.id_categoria, Producto.nombre)
    ).all()


def producto_en_venta(db: Session, id_producto: int) -> Producto:
    encontrado = db.get(Producto, id_producto, options=[joinedload(Producto.categoria)])
    if encontrado is None or not encontrado.activo or not encontrado.categoria.activa:
        raise NoEncontrado("Ese producto ya no está en la tienda")
    return encontrado


def listar(db: Session, pagina: Paginacion, buscar: str | None, id_categoria: int | None) -> dict[str, Any]:
    consulta = select(Producto).order_by(Producto.nombre, Producto.id_producto)
    if buscar:
        consulta = consulta.where(Producto.nombre.icontains(buscar.strip(), autoescape=True))
    if id_categoria:
        consulta = consulta.where(Producto.id_categoria == id_categoria)
    return pagina.listar(db, consulta)
