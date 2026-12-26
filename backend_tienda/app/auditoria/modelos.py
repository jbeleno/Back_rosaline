from datetime import datetime
from typing import Any

from sqlalchemy import JSON, TIMESTAMP, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..nucleo.base_datos import Base

Json = JSON().with_variant(JSONB(), "postgresql")


class AuditLog(Base):
    """Lo escriben los triggers de PostgreSQL; la aplicación solo lo lee."""

    __tablename__ = "audit_log"

    id_audit: Mapped[int] = mapped_column(primary_key=True, index=True)
    tabla_nombre: Mapped[str] = mapped_column(String(100), index=True)
    registro_id: Mapped[int] = mapped_column(index=True)
    accion: Mapped[str] = mapped_column(String(10), index=True)
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="SET NULL"), index=True
    )
    usuario_email: Mapped[str | None] = mapped_column(String(255))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    endpoint: Mapped[str | None] = mapped_column(String(255))
    datos_anteriores: Mapped[dict[str, Any] | None] = mapped_column(Json)
    datos_nuevos: Mapped[dict[str, Any] | None] = mapped_column(Json)
    cambios: Mapped[dict[str, Any] | None] = mapped_column(Json)
    fecha_accion: Mapped[datetime] = mapped_column(TIMESTAMP, index=True)
    metadatos_extra: Mapped[dict[str, Any] | None] = mapped_column("metadata", Json)
