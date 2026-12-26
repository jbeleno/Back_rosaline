from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Path, status

from ..catalogo.esquemas import Producto as ProductoEsquema
from ..catalogo.modelos import Producto
from ..clientes import consultas as clientes
from ..nucleo.base_datos import Sesion
from ..nucleo.borrado import borrar
from ..nucleo.paginacion import Pagina
from ..usuarios.identidad import Admin, Quien
from . import consultas, modelos, servicio
from .esquemas import Pedido, PedidoCreate

rutas = APIRouter(tags=["Pedidos"])


@rutas.post(
    "/pedidos/",
    summary="Crear pedido",
    response_model=Pedido,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Pedido creado exitosamente"},
        403: {"description": "Solo puedes crear pedidos para tu propia cuenta"},
        401: {"description": "No autenticado"},
    },
)
def crear_pedido(pedido: PedidoCreate, quien: Quien, db: Sesion) -> modelos.Pedido:
    """
    Crea un nuevo pedido.

    - Los clientes solo pueden crear pedidos para sí mismos.
    - Los administradores pueden crear pedidos para cualquier cliente.
    """
    clientes.exigir_propio(db, pedido.id_cliente, quien, "Solo puedes crear pedidos para tu propia cuenta")
    return servicio.crear(db, pedido, quien)


@rutas.get(
    "/pedidos/",
    summary="Listar pedidos",
    response_model=list[Pedido],
    responses={
        200: {"description": "Lista de pedidos"},
        401: {"description": "No autenticado"},
        403: {"description": "No tienes permisos para acceder a este recurso"},
    },
)
def listar_pedidos(quien: Quien, db: Sesion, pagina: Pagina) -> Sequence[modelos.Pedido]:
    """
    Listar pedidos.
    Los clientes solo pueden ver sus propios pedidos.
    Los administradores pueden ver todos los pedidos.
    """
    id_cliente = None if quien.es_admin else clientes.perfil_de(db, quien).id_cliente
    return consultas.listar(db, pagina, id_cliente=id_cliente)


@rutas.get("/pedidos/estado/{estado}", summary="Listar pedidos por estado", response_model=list[Pedido])
def listar_pedidos_por_estado(estado: str, quien: Quien, db: Sesion) -> Sequence[modelos.Pedido]:
    """
    Listar pedidos por estado.
    Los clientes solo pueden ver sus propios pedidos filtrados por estado.
    Los administradores pueden ver todos los pedidos filtrados por estado.
    """
    id_cliente = None if quien.es_admin else clientes.perfil_de(db, quien).id_cliente
    return consultas.listar(db, id_cliente=id_cliente, estado=estado)


@rutas.get(
    "/clientes/{cliente_id}/pedidos", summary="Obtener pedidos de un cliente", response_model=list[Pedido]
)
def pedidos_de_cliente(cliente_id: int, quien: Quien, db: Sesion) -> Sequence[modelos.Pedido]:
    """
    Obtener pedidos de un cliente.
    Los clientes solo pueden ver sus propios pedidos.
    Los administradores pueden ver pedidos de cualquier cliente.
    """
    clientes.exigir_propio(db, cliente_id, quien, "Solo puedes ver tus propios pedidos")
    return consultas.listar(db, id_cliente=cliente_id)


@rutas.get(
    "/pedidos/{pedido_id}",
    summary="Obtener pedido por ID",
    response_model=Pedido,
    responses={
        200: {"description": "Pedido encontrado"},
        404: {"description": "Pedido no encontrado"},
        403: {"description": "Solo puedes ver tus propios pedidos"},
        401: {"description": "No autenticado"},
    },
)
def obtener_pedido(
    pedido_id: Annotated[int, Path(description="ID del pedido")], quien: Quien, db: Sesion
) -> modelos.Pedido:
    """
    Obtiene un pedido específico por ID.

    - Los clientes solo pueden ver sus propios pedidos.
    - Los administradores pueden ver cualquier pedido.
    """
    pedido = consultas.obtener(db, pedido_id)
    quien.exigir_propiedad(pedido.cliente.id_usuario, "Solo puedes ver tus propios pedidos")
    return pedido


@rutas.get(
    "/pedidos/{pedido_id}/productos",
    summary="Obtener productos de un pedido",
    response_model=list[ProductoEsquema],
)
def productos_de_pedido(pedido_id: int, quien: Quien, db: Sesion) -> Sequence[Producto]:
    """
    Obtiene los productos de un pedido específico.
    Los clientes solo pueden ver productos de sus propios pedidos.
    Los administradores pueden ver productos de cualquier pedido.
    """
    consultas.exigir_propio(db, pedido_id, quien, "Solo puedes ver productos de tus propios pedidos")
    return consultas.productos(db, pedido_id)


@rutas.put("/pedidos/{pedido_id}", summary="Actualizar pedido", response_model=Pedido)
def actualizar_pedido(pedido_id: int, pedido: PedidoCreate, quien: Quien, db: Sesion) -> modelos.Pedido:
    """
    Actualizar pedido. Los clientes solo pueden actualizar sus propios pedidos.
    Los administradores pueden actualizar cualquier pedido.
    """
    actual = consultas.obtener(db, pedido_id)
    quien.exigir_propiedad(actual.cliente.id_usuario, "Solo puedes actualizar tus propios pedidos")
    return servicio.actualizar(db, actual, pedido, quien)


@rutas.delete("/pedidos/{pedido_id}", summary="Eliminar pedido", response_model=Pedido)
def eliminar_pedido(pedido_id: int, _: Admin, db: Sesion) -> Pedido:
    """Eliminar pedido. Solo accesible para administradores."""
    return borrar(db, consultas.obtener(db, pedido_id), Pedido)
