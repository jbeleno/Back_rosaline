"""Las cuentas, vistas por la administración."""

from typing import Annotated, Any

from fastapi import APIRouter, Query, status

from ..nucleo.base_datos import Sesion
from ..nucleo.paginacion import Listado, Pagina
from ..nucleo.tipos import UNA_LINEA, Id
from . import consultas, cuentas, modelos
from .esquemas import CambiarRol, Usuario
from .identidad import Admin
from .modelos import Rol

rutas = APIRouter(prefix="/admin/usuarios", tags=["Administración: cuentas"])


@rutas.get("", summary="Listar cuentas", response_model=Listado[Usuario])
def listar(
    _: Admin,
    db: Sesion,
    pagina: Pagina,
    rol: Rol | None = None,
    buscar: Annotated[str | None, Query(max_length=100, pattern=UNA_LINEA)] = None,
) -> dict[str, Any]:
    return consultas.listar(db, pagina, rol, buscar)


@rutas.put("/{id_usuario}/rol", summary="Cambiar el rol de una cuenta", response_model=Usuario)
def cambiar_rol(id_usuario: Id, datos: CambiarRol, quien: Admin, db: Sesion) -> modelos.Usuario:
    """Solo para super administradores."""
    return cuentas.cambiar_rol(db, id_usuario, datos.rol, quien)


@rutas.delete("/{id_usuario}", status_code=status.HTTP_204_NO_CONTENT, summary="Eliminar una cuenta")
def borrar(id_usuario: Id, quien: Admin, db: Sesion) -> None:
    cuentas.borrar(db, id_usuario, quien)
