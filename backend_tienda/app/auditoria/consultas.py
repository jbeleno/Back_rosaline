from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from fastapi import Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..nucleo.paginacion import Paginacion
from .modelos import AuditLog


@dataclass
class Filtros:
    tabla_nombre: Annotated[str | None, Query(description="Filtrar por nombre de tabla")] = None
    registro_id: Annotated[int | None, Query(description="Filtrar por ID de registro específico")] = None
    accion: Annotated[
        str | None, Query(description="Filtrar por tipo de acción (INSERT, UPDATE, DELETE)")
    ] = None
    usuario_id: Annotated[int | None, Query(description="Filtrar por usuario que realizó la acción")] = None
    fecha_desde: Annotated[datetime | None, Query(description="Filtrar desde una fecha específica")] = None
    fecha_hasta: Annotated[datetime | None, Query(description="Filtrar hasta una fecha específica")] = None


def listar(db: Session, filtros: Filtros, pagina: Paginacion) -> Sequence[AuditLog]:
    consulta = select(AuditLog).order_by(AuditLog.fecha_accion.desc(), AuditLog.id_audit.desc())
    if filtros.tabla_nombre:
        consulta = consulta.where(AuditLog.tabla_nombre == filtros.tabla_nombre)
    if filtros.registro_id:
        consulta = consulta.where(AuditLog.registro_id == filtros.registro_id)
    if filtros.accion:
        consulta = consulta.where(AuditLog.accion == filtros.accion)
    if filtros.usuario_id:
        consulta = consulta.where(AuditLog.usuario_id == filtros.usuario_id)
    if filtros.fecha_desde:
        consulta = consulta.where(AuditLog.fecha_accion >= filtros.fecha_desde)
    if filtros.fecha_hasta:
        consulta = consulta.where(AuditLog.fecha_accion <= filtros.fecha_hasta)
    return db.scalars(pagina.aplicar(consulta)).all()
