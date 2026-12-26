from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path

from ..nucleo.base_datos import Sesion
from ..nucleo.paginacion import Pagina, Paginacion
from ..usuarios.identidad import Admin
from . import consultas, modelos
from .esquemas import AuditLog

rutas = APIRouter(prefix="/audit", tags=["Auditoría"])

SOLO_ADMINISTRACION: dict[int | str, dict[str, Any]] = {
    401: {"description": "No autenticado"},
    403: {"description": "Solo administradores"},
}


@rutas.get(
    "/",
    summary="Listar logs de auditoría",
    response_model=list[AuditLog],
    responses={200: {"description": "Lista de logs de auditoría"}, **SOLO_ADMINISTRACION},
)
def listar_audit_logs(
    _: Admin, db: Sesion, pagina: Pagina, filtros: Annotated[consultas.Filtros, Depends()]
) -> Sequence[modelos.AuditLog]:
    """
    Obtiene logs de auditoría con filtros opcionales.

    **Solo accesible para administradores.**

    Filtros disponibles:
    - **tabla_nombre**: Filtrar por nombre de tabla
    - **registro_id**: Filtrar por ID de registro específico
    - **accion**: Filtrar por tipo de acción (INSERT, UPDATE, DELETE)
    - **usuario_id**: Filtrar por usuario que realizó la acción
    - **fecha_desde**: Filtrar desde una fecha específica
    - **fecha_hasta**: Filtrar hasta una fecha específica
    """
    return consultas.listar(db, filtros, pagina)


@rutas.get(
    "/{tabla_nombre}/{registro_id}",
    summary="Obtener historial de un registro",
    response_model=list[AuditLog],
    responses={200: {"description": "Historial del registro"}, **SOLO_ADMINISTRACION},
)
def obtener_historial_registro(
    tabla_nombre: Annotated[str, Path(description="Nombre de la tabla (ej: productos, usuarios)")],
    registro_id: Annotated[int, Path(description="ID del registro")],
    _: Admin,
    db: Sesion,
) -> Sequence[modelos.AuditLog]:
    """
    Obtiene el historial completo de cambios de un registro específico.

    **Solo accesible para administradores.**

    Ejemplos:
    - `GET /audit/productos/123` -> Historial completo del producto con ID 123
    - `GET /audit/usuarios/456` -> Historial completo del usuario con ID 456
    """
    filtros = consultas.Filtros(tabla_nombre=tabla_nombre, registro_id=registro_id)
    return consultas.listar(db, filtros, Paginacion())
