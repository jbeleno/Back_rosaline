from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AuditLog(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_audit: int
    tabla_nombre: str
    registro_id: int
    accion: str
    usuario_id: int | None
    usuario_email: str | None
    ip_address: str | None
    endpoint: str | None
    datos_anteriores: dict[str, Any] | None
    datos_nuevos: dict[str, Any] | None
    cambios: dict[str, Any] | None
    fecha_accion: datetime
