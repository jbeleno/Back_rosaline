from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..catalogo.modelos import Producto
from .esquemas import Linea
from .modelos import LineaCarrito


def leer(db: Session, id_usuario: int) -> Sequence[LineaCarrito]:
    return db.scalars(
        select(LineaCarrito).where(LineaCarrito.id_usuario == id_usuario).order_by(LineaCarrito.id_producto)
    ).all()


def vaciar(db: Session, id_usuario: int) -> None:
    db.execute(delete(LineaCarrito).where(LineaCarrito.id_usuario == id_usuario))


def reemplazar(db: Session, id_usuario: int, lineas: list[Linea]) -> Sequence[LineaCarrito]:
    """Deja el carrito como lo tiene el navegador; un producto que ya no existe se queda fuera."""
    cantidades = {linea.id_producto: linea.cantidad for linea in lineas}
    existen = db.scalars(select(Producto.id_producto).where(Producto.id_producto.in_(cantidades))).all()
    vaciar(db, id_usuario)
    db.add_all(
        LineaCarrito(id_usuario=id_usuario, id_producto=producto, cantidad=cantidades[producto])
        for producto in existen
    )
    db.commit()
    return leer(db, id_usuario)
