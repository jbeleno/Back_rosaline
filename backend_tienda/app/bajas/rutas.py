"""Baja de una cuenta o de un perfil: arrastra sus carritos y sus pedidos."""

from typing import Annotated

from fastapi import APIRouter, Path

from ..clientes import consultas as clientes
from ..clientes.esquemas import Cliente
from ..nucleo.base_datos import Sesion
from ..nucleo.borrado import borrar
from ..usuarios import consultas as usuarios
from ..usuarios import gestion
from ..usuarios.esquemas import Usuario
from ..usuarios.identidad import Admin

rutas = APIRouter()


@rutas.delete(
    "/usuarios/{usuario_id}",
    tags=["Usuarios"],
    summary="Eliminar usuario",
    response_model=Usuario,
    responses={
        200: {"description": "Usuario eliminado exitosamente"},
        404: {"description": "Usuario no encontrado"},
        401: {"description": "No autenticado"},
        403: {"description": "Solo administradores o no puedes eliminar a otro administrador"},
    },
)
def eliminar_usuario(
    usuario_id: Annotated[int, Path(description="ID del usuario")], quien: Admin, db: Sesion
) -> Usuario:
    """
    Elimina un usuario del sistema.

    **Solo accesible para administradores o super administradores.**

    **Restricciones**:
    - **Admin**:
      - Puede eliminar usuarios con rol "cliente"
      - NO puede eliminar a otros administradores o super administradores
      - NO puede eliminarse a sí mismo
    - **Super Admin**:
      - Puede eliminar a todos los usuarios (admin, super_admin, cliente)
      - NO puede eliminarse a sí mismo
    """
    usuario = usuarios.obtener(db, usuario_id)
    gestion.exigir_puede_borrar(quien, usuario)
    return borrar(db, usuario, Usuario)


@rutas.delete("/clientes/{cliente_id}", tags=["Clientes"], summary="Eliminar cliente", response_model=Cliente)
def eliminar_cliente(cliente_id: int, _: Admin, db: Sesion) -> Cliente:
    """Eliminar cliente. Solo accesible para administradores."""
    return borrar(db, clientes.obtener(db, cliente_id), Cliente)
