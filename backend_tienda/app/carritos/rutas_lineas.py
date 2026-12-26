from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Query, status

from ..clientes import consultas as clientes
from ..nucleo.base_datos import Sesion
from ..nucleo.borrado import borrar
from ..nucleo.errores import SinPermiso
from ..nucleo.paginacion import Pagina
from ..usuarios.identidad import Quien
from . import consultas, modelos, servicio
from .esquemas import DetalleCarrito, DetalleCarritoCreate

rutas = APIRouter(prefix="/detalle_carrito", tags=["Carritos"])


@rutas.post(
    "/",
    summary="Crear detalle de carrito",
    response_model=DetalleCarrito,
    status_code=status.HTTP_201_CREATED,
)
def crear_detalle_carrito(detalle: DetalleCarritoCreate, quien: Quien, db: Sesion) -> modelos.DetalleCarrito:
    """
    Crear detalle de carrito. Los clientes solo pueden agregar detalles a sus propios carritos.
    Los administradores pueden agregar detalles a cualquier carrito.
    """
    consultas.exigir_propio(
        db, detalle.id_carrito, quien, "Solo puedes agregar productos a tus propios carritos"
    )
    return servicio.crear_linea(db, detalle)


@rutas.get("/", summary="Listar detalles de carrito", response_model=list[DetalleCarrito])
def listar_detalles_carrito(
    quien: Quien,
    db: Sesion,
    pagina: Pagina,
    carrito_id: Annotated[int | None, Query(description="ID del carrito para filtrar detalles")] = None,
) -> Sequence[modelos.DetalleCarrito]:
    """
    Listar detalles de carrito.
    Los clientes solo pueden ver detalles de sus propios carritos.
    Los administradores pueden ver todos los detalles.
    Si se proporciona carrito_id, se filtran los detalles de ese carrito.
    """
    id_cliente = None if quien.es_admin else clientes.perfil_de(db, quien).id_cliente
    if carrito_id is not None:
        consultas.exigir_propio(db, carrito_id, quien, "Solo puedes ver detalles de tus propios carritos")
    return consultas.lineas(db, pagina, id_cliente, carrito_id)


@rutas.put("/{detalle_id}", summary="Actualizar detalle de carrito", response_model=DetalleCarrito)
def actualizar_detalle_carrito(
    detalle_id: int, detalle: DetalleCarritoCreate, quien: Quien, db: Sesion
) -> modelos.DetalleCarrito:
    """
    Actualizar detalle de carrito. Los clientes solo pueden actualizar detalles de sus propios carritos.
    Los administradores pueden actualizar cualquier detalle.
    """
    linea = consultas.linea(db, detalle_id)
    quien.exigir_propiedad(
        linea.carrito.cliente.id_usuario, "Solo puedes actualizar detalles de tus propios carritos"
    )
    if not quien.es_admin and detalle.id_carrito != linea.id_carrito:
        raise SinPermiso("No puedes mover un producto a otro carrito")
    return servicio.actualizar_linea(db, linea, detalle)


@rutas.delete("/{detalle_id}", summary="Eliminar detalle de carrito", response_model=DetalleCarrito)
def eliminar_detalle_carrito(detalle_id: int, quien: Quien, db: Sesion) -> DetalleCarrito:
    """
    Eliminar detalle de carrito. Los clientes solo pueden eliminar detalles de sus propios carritos.
    Los administradores pueden eliminar cualquier detalle.
    """
    linea = consultas.linea(db, detalle_id)
    quien.exigir_propiedad(
        linea.carrito.cliente.id_usuario, "Solo puedes eliminar detalles de tus propios carritos"
    )
    return borrar(db, linea, DetalleCarrito)
