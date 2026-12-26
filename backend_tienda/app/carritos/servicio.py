from collections.abc import Collection, Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..catalogo.modelos import Producto
from .esquemas import Linea
from .modelos import LineaCarrito

CERROJO = 1


def leer(db: Session, id_usuario: int) -> Sequence[LineaCarrito]:
    return db.scalars(
        select(LineaCarrito).where(LineaCarrito.id_usuario == id_usuario).order_by(LineaCarrito.id_producto)
    ).all()


def quitar(db: Session, id_usuario: int, productos: Collection[int]) -> None:
    db.execute(
        delete(LineaCarrito).where(
            LineaCarrito.id_usuario == id_usuario, LineaCarrito.id_producto.in_(productos)
        )
    )


def reemplazar(db: Session, id_usuario: int, lineas: list[Linea]) -> Sequence[LineaCarrito]:
    """Deja el carrito como lo tiene el navegador; un producto que ya no existe se queda fuera."""
    cantidades = {linea.id_producto: linea.cantidad for linea in lineas}
    # Dos pestañas guardando a la vez: de una en una
    db.execute(select(func.pg_advisory_xact_lock(CERROJO, id_usuario)))
    existen = db.scalars(select(Producto.id_producto).where(Producto.id_producto.in_(cantidades))).all()
    db.execute(delete(LineaCarrito).where(LineaCarrito.id_usuario == id_usuario))
    db.add_all(
        LineaCarrito(id_usuario=id_usuario, id_producto=producto, cantidad=cantidades[producto])
        for producto in existen
    )
    db.commit()
    return leer(db, id_usuario)
