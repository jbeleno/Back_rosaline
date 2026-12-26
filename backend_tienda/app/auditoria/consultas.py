from dataclasses import dataclass
from typing import Annotated, Any, Literal

from fastapi import Query
from pydantic import AwareDatetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..nucleo.paginacion import Paginacion
from ..nucleo.tipos import UNA_LINEA, Id
from .modelos import AuditLog


@dataclass
class Filtros:
    tabla: Annotated[str | None, Query(max_length=100, pattern=UNA_LINEA)] = None
    registro: Id | None = None
    accion: Literal["INSERT", "UPDATE", "DELETE"] | None = None
    usuario: Id | None = None
    desde: AwareDatetime | None = None
    hasta: AwareDatetime | None = None


def listar(db: Session, filtros: Filtros, pagina: Paginacion) -> dict[str, Any]:
    consulta = select(AuditLog).order_by(AuditLog.fecha_accion.desc(), AuditLog.id_audit.desc())
    iguales = {
        AuditLog.tabla_nombre: filtros.tabla,
        AuditLog.registro_id: filtros.registro,
        AuditLog.accion: filtros.accion,
        AuditLog.usuario_id: filtros.usuario,
    }
    consulta = consulta.where(*(columna == valor for columna, valor in iguales.items() if valor is not None))
    if filtros.desde:
        consulta = consulta.where(AuditLog.fecha_accion >= filtros.desde)
    if filtros.hasta:
        consulta = consulta.where(AuditLog.fecha_accion < filtros.hasta)
    return pagina.listar(db, consulta)
