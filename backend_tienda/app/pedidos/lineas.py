"""Productos de un pedido."""

from sqlalchemy.orm import Session

from ..catalogo.modelos import Producto
from ..catalogo.servicio import exigir_disponible
from ..nucleo.errores import ErrorDeNegocio, NoEncontrado
from .esquemas import DetallePedidoCreate
from .modelos import DetallePedido, Pedido


def _producto(db: Session, id_producto: int) -> Producto:
    producto = db.get(Producto, id_producto)
    if producto is None:
        raise NoEncontrado(f"Producto con ID {id_producto} no encontrado")
    return producto


def crear(db: Session, datos: DetallePedidoCreate) -> DetallePedido:
    if db.get(Pedido, datos.id_pedido) is None:
        raise NoEncontrado(f"Pedido con ID {datos.id_pedido} no encontrado")
    producto = _producto(db, datos.id_producto)
    exigir_disponible(producto, datos.cantidad)

    linea = DetallePedido(
        id_pedido=datos.id_pedido,
        id_producto=datos.id_producto,
        cantidad=datos.cantidad,
        precio_unitario=producto.precio,
        subtotal=datos.cantidad * producto.precio,
    )
    producto.cantidad -= datos.cantidad
    db.add(linea)
    db.commit()
    return linea


def actualizar(db: Session, linea: DetallePedido, datos: DetallePedidoCreate) -> DetallePedido:
    cambia_producto = datos.id_producto != linea.id_producto
    producto = _producto(db, datos.id_producto)
    if cambia_producto:
        exigir_disponible(producto, 0)
    if datos.cantidad != linea.cantidad:
        disponible = producto.cantidad + linea.cantidad
        if disponible < datos.cantidad:
            raise ErrorDeNegocio(
                f"Inventario insuficiente. Disponible: {disponible}, Solicitado: {datos.cantidad}"
            )
        producto.cantidad = disponible - datos.cantidad
    if cambia_producto:
        linea.precio_unitario = producto.precio

    linea.id_pedido = datos.id_pedido
    linea.id_producto = datos.id_producto
    linea.cantidad = datos.cantidad
    linea.subtotal = datos.cantidad * linea.precio_unitario
    db.commit()
    return linea
