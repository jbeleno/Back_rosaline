"""Reserva y devolución de existencias. Siempre en orden de producto, para que dos compras no se bloqueen."""

from collections.abc import Mapping

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..catalogo.modelos import Categoria, Producto
from ..nucleo.errores import Conflicto
from .modelos import Pedido


def bloquear(db: Session, cantidades: Mapping[int, int]) -> dict[int, Producto]:
    """Los productos, a salvo de otras compras hasta acabar la transacción. Falla si alguno no alcanza."""
    productos = {
        producto.id_producto: producto
        for producto in db.scalars(
            select(Producto)
            .join(Producto.categoria)
            .where(Producto.id_producto.in_(cantidades), Producto.activo, Categoria.activa)
            .order_by(Producto.id_producto)
            # `key_share`: no choca con quien guarda en su carrito uno de estos productos
            .with_for_update(of=Producto, key_share=True)
            .execution_options(populate_existing=True)
        )
    }
    problemas = []
    for id_producto, cantidad in cantidades.items():
        producto = productos.get(id_producto)
        quedan = 0 if producto is None else cantidad if producto.por_encargo else producto.existencias
        if quedan < cantidad:
            problemas.append({"id_producto": id_producto, "quedan": quedan})
    if problemas:
        raise Conflicto(
            "Algo de tu carrito se ha agotado mientras comprabas", motivo="existencias", problemas=problemas
        )
    return productos


def devolver(db: Session, pedido: Pedido) -> None:
    lineas = [linea for linea in pedido.lineas if linea.descuenta_existencias]
    for linea in sorted(lineas, key=lambda linea: linea.id_producto):
        db.execute(
            update(Producto)
            .where(Producto.id_producto == linea.id_producto)
            .values(existencias=Producto.existencias + linea.cantidad)
        )
