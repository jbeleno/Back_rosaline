from typing import Annotated, Any

from fastapi import APIRouter, Depends

from ..nucleo.base_datos import Sesion
from ..nucleo.paginacion import Listado, Pagina
from ..usuarios.identidad import Admin
from . import consultas
from .esquemas import AuditLog

rutas = APIRouter(prefix="/admin/auditoria", tags=["Administración: auditoría"])


@rutas.get("", summary="Quién cambió qué y cuándo", response_model=Listado[AuditLog])
def listar(
    _: Admin, db: Sesion, pagina: Pagina, filtros: Annotated[consultas.Filtros, Depends()]
) -> dict[str, Any]:
    """Lo escriben los triggers de PostgreSQL: recoge también lo que se cambie fuera de la API."""
    return consultas.listar(db, filtros, pagina)
