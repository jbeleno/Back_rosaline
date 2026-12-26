from datetime import datetime
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict

SECRETOS = {"contraseña", "token_confirmacion", "token_reset"}


def _sin_secretos(datos: dict[str, Any] | None) -> dict[str, Any] | None:
    return datos and {clave: valor for clave, valor in datos.items() if clave not in SECRETOS}


# Las filas antiguas pueden traer el hash de la contraseña o un PIN
Datos = Annotated[dict[str, Any] | None, AfterValidator(_sin_secretos)]


class AuditLog(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tabla_nombre: str
    registro_id: int
    accion: str
    usuario_id: int | None = None
    usuario_email: str | None = None
    ip_address: str | None = None
    endpoint: str | None = None
    fecha_accion: datetime
    id_audit: int
    datos_anteriores: Datos = None
    datos_nuevos: Datos = None
    cambios: Datos = None
    metadatos_extra: dict[str, Any] | None = None
