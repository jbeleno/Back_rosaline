from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Query, status

from ..clientes import consultas as clientes
from ..nucleo.base_datos import Sesion
from ..nucleo.borrado import borrar
from ..nucleo.errores import SinPermiso
from ..nucleo.paginacion import Pagina
from ..usuarios.identidad import Quien
from . import consultas, lineas, modelos, servicio
from .esquemas import DetallePedido, DetallePedidoCreate

rutas = APIRouter(prefix="/detalle_pedidos", tags=["Pedidos"])


@rutas.post(
    "/", summary="Crear detalle de pedido", response_model=DetallePedido, status_code=status.HTTP_201_CREATED
)
def crear_detalle_pedido(detalle: DetallePedidoCreate, quien: Quien, db: Sesion) -> modelos.DetallePedido:
    """
    Crear detalle de pedido. Los clientes solo pueden agregar detalles a sus propios pedidos.
    Los administradores pueden agregar detalles a cualquier pedido.
    """
    if not quien.es_admin:
        pedido = consultas.obtener(db, detalle.id_pedido)
        quien.exigir_propiedad(
            pedido.cliente.id_usuario, "Solo puedes agregar detalles a tus propios pedidos"
        )
        servicio.exigir_abierto(pedido, quien)
    return lineas.crear(db, detalle)


@rutas.get("/", summary="Listar detalles de pedidos", response_model=list[DetallePedido])
def listar_detalles_pedido(
    quien: Quien,
    db: Sesion,
    pagina: Pagina,
    pedido_id: Annotated[int | None, Query(description="ID del pedido para filtrar detalles")] = None,
) -> Sequence[modelos.DetallePedido]:
    """
    Listar detalles de pedidos.
    Los clientes solo pueden ver detalles de sus propios pedidos.
    Los administradores pueden ver todos los detalles.
    Si se proporciona pedido_id, se filtran los detalles de ese pedido.
    """
    id_cliente = None if quien.es_admin else clientes.perfil_de(db, quien).id_cliente
    if pedido_id is not None:
        consultas.exigir_propio(db, pedido_id, quien, "Solo puedes ver detalles de tus propios pedidos")
    return consultas.lineas(db, pagina, id_cliente, pedido_id)


@rutas.put("/{detalle_id}", summary="Actualizar detalle de pedido", response_model=DetallePedido)
def actualizar_detalle_pedido(
    detalle_id: int, detalle: DetallePedidoCreate, quien: Quien, db: Sesion
) -> modelos.DetallePedido:
    """
    Actualizar detalle de pedido. Los clientes solo pueden actualizar detalles de sus propios pedidos.
    Los administradores pueden actualizar cualquier detalle.
    """
    linea = consultas.linea(db, detalle_id)
    quien.exigir_propiedad(
        linea.pedido.cliente.id_usuario, "Solo puedes actualizar detalles de tus propios pedidos"
    )
    if not quien.es_admin and detalle.id_pedido != linea.id_pedido:
        raise SinPermiso("No puedes mover un detalle a otro pedido")
    servicio.exigir_abierto(linea.pedido, quien)
    return lineas.actualizar(db, linea, detalle)


@rutas.delete("/{detalle_id}", summary="Eliminar detalle de pedido", response_model=DetallePedido)
def eliminar_detalle_pedido(detalle_id: int, quien: Quien, db: Sesion) -> DetallePedido:
    """
    Eliminar detalle de pedido. Los clientes solo pueden eliminar detalles de sus propios pedidos.
    Los administradores pueden eliminar cualquier detalle.
    """
    linea = consultas.linea(db, detalle_id)
    quien.exigir_propiedad(
        linea.pedido.cliente.id_usuario, "Solo puedes eliminar detalles de tus propios pedidos"
    )
    servicio.exigir_abierto(linea.pedido, quien)
    return borrar(db, linea, DetallePedido)
