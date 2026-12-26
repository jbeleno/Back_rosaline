from sqlalchemy.orm import Session

from ..nucleo.errores import ErrorDeNegocio, NoEncontrado
from . import consultas
from .esquemas import CategoriaCreate, ProductoCreate
from .modelos import ACTIVO, Categoria, Producto


def crear_categoria(db: Session, datos: CategoriaCreate) -> Categoria:
    categoria = Categoria(**datos.model_dump())
    db.add(categoria)
    db.commit()
    return categoria


def actualizar_categoria(db: Session, id_categoria: int, datos: CategoriaCreate) -> Categoria:
    categoria = consultas.categoria(db, id_categoria)
    for campo, valor in datos.model_dump().items():
        setattr(categoria, campo, valor)
    db.commit()
    return categoria


def _exigir_categoria_activa(db: Session, id_categoria: int, si_inactiva: str) -> None:
    categoria = db.get(Categoria, id_categoria)
    if categoria is None:
        raise NoEncontrado(f"Categoría con ID {id_categoria} no encontrada")
    if categoria.estado != ACTIVO:
        raise ErrorDeNegocio(si_inactiva.format(categoria.nombre))


def crear_producto(db: Session, datos: ProductoCreate) -> Producto:
    _exigir_categoria_activa(
        db, datos.id_categoria, "No se pueden crear productos en la categoría '{}' porque está inactiva"
    )
    producto = Producto(**datos.model_dump())
    db.add(producto)
    db.commit()
    return producto


def actualizar_producto(db: Session, id_producto: int, datos: ProductoCreate) -> Producto:
    producto = consultas.producto(db, id_producto)
    if datos.id_categoria != producto.id_categoria:
        _exigir_categoria_activa(
            db, datos.id_categoria, "No se puede asignar el producto a la categoría '{}' porque está inactiva"
        )
    for campo, valor in datos.model_dump().items():
        setattr(producto, campo, valor)
    db.commit()
    return producto


def exigir_disponible(producto: Producto, cantidad: int) -> None:
    if producto.estado != ACTIVO:
        raise ErrorDeNegocio(
            f"El producto '{producto.nombre}' no está disponible (estado: {producto.estado})"
        )
    if producto.cantidad < cantidad:
        raise ErrorDeNegocio(
            f"Inventario insuficiente para el producto {producto.nombre}. "
            f"Disponible: {producto.cantidad}, Solicitado: {cantidad}"
        )
