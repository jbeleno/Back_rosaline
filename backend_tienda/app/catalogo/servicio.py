from pydantic import BaseModel
from sqlalchemy import exists, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..nucleo.base_datos import Base
from ..nucleo.errores import Conflicto
from . import consultas, imagenes
from .esquemas import DatosCategoria, DatosProducto, ProductoNuevo
from .modelos import Categoria, Producto


def _copiar(datos: BaseModel, registro: Base, *, solo_lo_enviado: bool = False) -> None:
    for campo, valor in datos.model_dump(exclude_unset=solo_lo_enviado).items():
        setattr(registro, campo, valor)


def _borrar(db: Session, registro: Base, en_uso: str) -> None:
    db.delete(registro)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise Conflicto(en_uso) from error


def _soltar_foto(db: Session, url: str | None) -> None:
    """Borra sus ficheros, si ningún otro producto la enseña."""
    nombre = imagenes.nombre_de(url)
    if nombre and not db.scalar(select(exists().where(Producto.imagen_url.contains(nombre)))):
        imagenes.borrar(nombre)


def guardar_categoria(db: Session, datos: DatosCategoria, id_categoria: int | None = None) -> Categoria:
    categoria = consultas.categoria(db, id_categoria) if id_categoria else Categoria()
    _copiar(datos, categoria)
    db.add(categoria)
    db.commit()
    return categoria


def borrar_categoria(db: Session, id_categoria: int) -> None:
    _borrar(
        db, consultas.categoria(db, id_categoria), "Tiene productos: muévelos a otra o desactiva la categoría"
    )


def crear_producto(db: Session, datos: ProductoNuevo) -> Producto:
    consultas.categoria(db, datos.id_categoria)
    producto = Producto()
    _copiar(datos, producto)
    db.add(producto)
    db.commit()
    return producto


def actualizar_producto(db: Session, id_producto: int, datos: DatosProducto) -> Producto:
    """Lo que no venga se queda como estaba: olvidarse de la foto no la borra."""
    producto = consultas.producto(db, id_producto)
    consultas.categoria(db, datos.id_categoria)
    anterior = producto.imagen_url
    _copiar(datos, producto, solo_lo_enviado=True)
    if producto.imagen_url != anterior:
        producto.imagen_anchos = None
    db.commit()
    if producto.imagen_url != anterior:
        _soltar_foto(db, anterior)
    return producto


def cambiar_existencias(db: Session, id_producto: int, cambio: int) -> Producto:
    """Suma sobre lo que haya en ese momento: una venta simultánea no se pierde."""
    producto = consultas.producto(db, id_producto)
    quedan = db.scalar(
        update(Producto)
        .where(Producto.id_producto == id_producto, Producto.existencias + cambio >= 0)
        .values(existencias=Producto.existencias + cambio)
        .returning(Producto.existencias)
        .execution_options(synchronize_session=False)
    )
    if quedan is None:
        db.refresh(producto)
        raise Conflicto(f"Solo quedan {producto.existencias}")
    db.commit()
    db.refresh(producto)
    return producto


def poner_imagen(db: Session, id_producto: int, contenido: bytes) -> Producto:
    producto = consultas.producto(db, id_producto)
    anterior = producto.imagen_url
    producto.imagen_url, producto.imagen_anchos = imagenes.guardar(contenido)
    db.commit()
    _soltar_foto(db, anterior)
    return producto


def borrar_producto(db: Session, id_producto: int) -> None:
    producto = consultas.producto(db, id_producto)
    imagen = producto.imagen_url
    _borrar(db, producto, "Aparece en pedidos: desactívalo para dejar de venderlo")
    _soltar_foto(db, imagen)
