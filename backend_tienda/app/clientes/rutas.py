from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import APIRouter, Path, status

from ..nucleo.base_datos import Sesion
from ..nucleo.errores import NoEncontrado
from ..nucleo.paginacion import Pagina
from ..usuarios.identidad import Admin, Quien
from . import consultas, modelos, servicio
from .esquemas import Cliente, ClienteCreate

rutas = APIRouter(prefix="/clientes", tags=["Clientes"])

PERFIL: dict[int | str, dict[str, Any]] = {
    200: {"description": "Cliente encontrado"},
    404: {"description": "Cliente no encontrado"},
    403: {"description": "No tienes permisos para ver este perfil"},
    401: {"description": "No autenticado"},
}


@rutas.post(
    "/",
    summary="Crear cliente",
    response_model=Cliente,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Cliente creado exitosamente"},
        403: {"description": "No tienes permisos para crear este perfil"},
        401: {"description": "No autenticado"},
    },
)
def crear_cliente(cliente: ClienteCreate, quien: Quien, db: Sesion) -> modelos.Cliente:
    """
    Crear perfil de cliente.

    - Los clientes solo pueden crear su propio perfil.
    - Los administradores pueden crear cualquier perfil.
    """
    quien.exigir_propiedad(cliente.id_usuario, "Solo puedes crear tu propio perfil de cliente")
    return servicio.crear(db, cliente)


@rutas.get(
    "/",
    summary="Listar clientes",
    response_model=list[Cliente],
    responses={
        200: {"description": "Lista de clientes"},
        401: {"description": "No autenticado"},
        403: {"description": "Solo administradores"},
    },
)
def listar_clientes(_: Admin, db: Sesion, pagina: Pagina) -> Sequence[modelos.Cliente]:
    """
    Lista todos los clientes.

    **Solo accesible para administradores.**
    """
    return consultas.listar(db, pagina)


@rutas.get(
    "/usuario/{id_usuario}",
    summary="Obtener cliente por ID de usuario",
    response_model=Cliente,
    responses=PERFIL,
)
def obtener_cliente_por_usuario(
    id_usuario: Annotated[int, Path(description="ID del usuario")], quien: Quien, db: Sesion
) -> modelos.Cliente:
    """
    Obtiene el perfil de cliente por ID de usuario.

    - Los clientes solo pueden ver su propio perfil.
    - Los administradores pueden ver cualquier perfil.
    """
    quien.exigir_propiedad(id_usuario, "No tienes permisos para acceder a este recurso")
    cliente = consultas.de_usuario(db, id_usuario)
    if cliente is None:
        raise NoEncontrado("Cliente no encontrado")
    return cliente


@rutas.get("/{cliente_id}", summary="Obtener cliente por ID", response_model=Cliente, responses=PERFIL)
def obtener_cliente(
    cliente_id: Annotated[int, Path(description="ID del cliente")], quien: Quien, db: Sesion
) -> modelos.Cliente:
    """
    Obtiene un cliente específico por ID.

    - Los clientes solo pueden ver su propio perfil.
    - Los administradores pueden ver cualquier perfil.
    """
    cliente = consultas.obtener(db, cliente_id)
    quien.exigir_propiedad(cliente.id_usuario, "Solo puedes ver tu propio perfil")
    return cliente


@rutas.put("/{cliente_id}", summary="Actualizar cliente", response_model=Cliente)
def actualizar_cliente(cliente_id: int, cliente: ClienteCreate, quien: Quien, db: Sesion) -> modelos.Cliente:
    """
    Actualizar cliente. Los clientes solo pueden actualizar su propio perfil.
    Los administradores pueden actualizar cualquier perfil.
    """
    actual = consultas.obtener(db, cliente_id)
    quien.exigir_propiedad(actual.id_usuario, "No tienes permisos para actualizar este cliente")
    quien.exigir_propiedad(cliente.id_usuario, "No puedes pasar tu perfil a otra cuenta")
    return servicio.actualizar(db, actual, cliente)
