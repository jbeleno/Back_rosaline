from sqlalchemy.orm import Session

from ..catalogo.modelos import Producto
from ..catalogo.servicio import exigir_disponible
from ..clientes.modelos import Cliente
from ..nucleo.errores import ErrorDeNegocio, NoEncontrado
from ..nucleo.reloj import ahora
from .esquemas import CarritoCreate, DetalleCarritoCreate
from .modelos import ACTIVO, Carrito, DetalleCarrito


def crear(db: Session, datos: CarritoCreate) -> Carrito:
    if db.get(Cliente, datos.id_cliente) is None:
        raise NoEncontrado(f"Cliente con ID {datos.id_cliente} no encontrado")
    carrito = Carrito(**datos.model_dump(), fecha_creacion=ahora())
    db.add(carrito)
    db.commit()
    return carrito


def actualizar(db: Session, carrito: Carrito, datos: CarritoCreate) -> Carrito:
    carrito.id_cliente = datos.id_cliente
    carrito.estado = datos.estado or ACTIVO
    db.commit()
    return carrito


def _producto_y_carrito(db: Session, datos: DetalleCarritoCreate, si_cerrado: str) -> Producto:
    """El producto que se va a poner, con el carrito de destino ya comprobado."""
    carrito = db.get(Carrito, datos.id_carrito)
    if carrito is None:
        raise NoEncontrado(f"Carrito con ID {datos.id_carrito} no encontrado")
    producto = db.get(Producto, datos.id_producto)
    if producto is None:
        raise NoEncontrado(f"Producto con ID {datos.id_producto} no encontrado")
    if carrito.estado != ACTIVO:
        raise ErrorDeNegocio(si_cerrado.format(carrito.estado))
    return producto


def crear_linea(db: Session, datos: DetalleCarritoCreate) -> DetalleCarrito:
    producto = _producto_y_carrito(db, datos, "No se pueden agregar productos a un carrito con estado '{}'")
    exigir_disponible(producto, datos.cantidad)
    linea = DetalleCarrito(
        id_carrito=datos.id_carrito,
        id_producto=datos.id_producto,
        cantidad=datos.cantidad,
        precio_unitario=producto.precio,
        subtotal=datos.cantidad * producto.precio,
    )
    db.add(linea)
    db.commit()
    return linea


def actualizar_linea(db: Session, linea: DetalleCarrito, datos: DetalleCarritoCreate) -> DetalleCarrito:
    producto = _producto_y_carrito(
        db, datos, "No se puede modificar un detalle de carrito cuando el carrito está en estado '{}'"
    )
    if (datos.id_producto, datos.cantidad) != (linea.id_producto, linea.cantidad):
        exigir_disponible(producto, datos.cantidad)
    linea.id_carrito = datos.id_carrito
    linea.id_producto = datos.id_producto
    linea.cantidad = datos.cantidad
    linea.precio_unitario = producto.precio
    linea.subtotal = datos.cantidad * producto.precio
    db.commit()
    return linea
