from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..nucleo.base_datos import Base


class AuditLog(Base):
    """Lo escriben los triggers de PostgreSQL; la aplicación solo lo lee."""

    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_log_fecha", text("fecha_accion DESC"), text("id_audit DESC")),
        Index("ix_audit_log_registro", "tabla_nombre", "registro_id", text("fecha_accion DESC")),
        Index("ix_audit_log_usuario", "usuario_id", text("fecha_accion DESC")),
    )

    id_audit: Mapped[int] = mapped_column(primary_key=True)
    tabla_nombre: Mapped[str] = mapped_column(String(100))
    registro_id: Mapped[int]
    accion: Mapped[str] = mapped_column(String(10))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id_usuario", ondelete="SET NULL"))
    usuario_email: Mapped[str | None] = mapped_column(String(255))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    endpoint: Mapped[str | None] = mapped_column(String(255))
    datos_anteriores: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    datos_nuevos: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    cambios: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    fecha_accion: Mapped[datetime]
