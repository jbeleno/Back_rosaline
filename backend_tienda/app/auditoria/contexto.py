"""Añade a cada fila de auditoría quién hizo la petición, desde dónde y con qué endpoint."""

from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from typing import Any

from fastapi import FastAPI, Request, Response
from sqlalchemy import Connection, event, inspect, text
from sqlalchemy.orm import Mapper

from ..modelos import Base
from ..usuarios import tokens
from .modelos import AuditLog

SIN_USUARIO = {"/login", "/usuarios/"}

# ContextVar: cada petición concurrente conserva su propio contexto
_contexto: ContextVar[dict[str, Any] | None] = ContextVar("contexto_auditoria", default=None)

# El trigger de PostgreSQL ya ha creado la fila; aquí solo se completa
COMPLETAR = text("""
    UPDATE audit_log
    SET usuario_id = :usuario_id, usuario_email = :usuario_email, ip_address = :ip, endpoint = :endpoint
    WHERE id_audit = (
        SELECT id_audit FROM audit_log
        WHERE tabla_nombre = :tabla AND registro_id = :registro AND accion = :accion
            AND fecha_accion > NOW() - INTERVAL '2 seconds'
        ORDER BY fecha_accion DESC
        LIMIT 1
    )
""")


async def _recoger_contexto(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    ruta = request.url.path
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    quien = (tokens.leer(token) if token and ruta not in SIN_USUARIO else None) or {}
    marca = _contexto.set(
        {
            "usuario_id": quien.get("id_usuario"),
            "usuario_email": quien.get("sub"),
            "ip": request.client.host if request.client else None,
            "endpoint": f"{request.method} {ruta}",
        }
    )
    try:
        return await call_next(request)
    finally:
        _contexto.reset(marca)


def _al(accion: str) -> Callable[[Mapper[Any], Connection, Any], None]:
    def completar(_: Mapper[Any], connection: Connection, registro: Any) -> None:
        contexto = _contexto.get()
        if contexto is None or connection.dialect.name != "postgresql":
            return
        clave = inspect(registro).mapper.primary_key_from_instance(registro)[0]
        connection.execute(
            COMPLETAR, {**contexto, "tabla": registro.__tablename__, "registro": clave, "accion": accion}
        )

    return completar


def registrar_auditoria(app: FastAPI) -> None:
    app.middleware("http")(_recoger_contexto)
    for mapper in Base.registry.mappers:
        if mapper.class_ is not AuditLog:
            event.listen(mapper, "after_insert", _al("INSERT"))
            event.listen(mapper, "after_update", _al("UPDATE"))
            event.listen(mapper, "after_delete", _al("DELETE"))
