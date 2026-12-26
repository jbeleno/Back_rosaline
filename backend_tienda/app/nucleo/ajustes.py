"""Toda la configuración del servicio sale de aquí: variables de entorno o el `.env` del backend."""

from datetime import time
from decimal import Decimal
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Literal, Self
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]
SEMANA = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
CLAVE_DE_EJEMPLO = "cambia-esta-clave"


class Ajustes(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ / ".env", env_ignore_empty=True, extra="ignore")

    environment: Literal["development", "production"] = "development"
    log_level: str = "INFO"

    database_url: str
    db_pool_size: int = 10
    db_max_overflow: int = 5
    db_pool_timeout: int = 30
    db_pool_recycle: int = 3600

    secret_key: SecretStr = Field(min_length=32)
    access_token_expire_minutes: int = 60

    cors_origins: str = "*"
    frontend_url: str = "http://localhost:3000"
    medios_dir: Path = RAIZ / "medios"

    # La tienda
    moneda: str = Field(default="USD", pattern="^[A-Z]{3}$")
    costo_domicilio: Decimal = Field(default=Decimal("0"), ge=0, decimal_places=2)
    zona_horaria: str = "America/Bogota"
    franjas: str = "08:00-11:00,11:00-15:00,15:00-19:00"
    dias_cerrados: str = "domingo"
    cupo_por_franja: int = Field(default=20, ge=1)
    dias_para_encargar: int = Field(default=30, ge=1, le=90)
    pago_al_recibir: bool = True
    reserva_minutos: int = Field(default=30, ge=5)
    # 0 lo apaga; `python -m app.pedidos.liberador` hace una pasada suelta
    revisar_reservas_segundos: int = Field(default=60, ge=0)

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from_email: str | None = None
    smtp_from_name: str = "Rosaline Bakery"

    paypal_simulado: bool = False
    paypal_client_id: str | None = None
    paypal_client_secret: SecretStr | None = None
    paypal_api_url: str = "https://api-m.sandbox.paypal.com"

    @field_validator("database_url")
    @classmethod
    def _con_psycopg(cls, url: str) -> str:
        if not url.startswith("postgres"):
            raise ValueError("la tienda necesita PostgreSQL")
        return "postgresql+psycopg://" + url.split("://", 1)[1]

    @model_validator(mode="after")
    def _segura_en_produccion(self) -> Self:
        if self.environment != "production":
            return self
        if self.secret_key.get_secret_value().startswith(CLAVE_DE_EJEMPLO):
            raise ValueError("SECRET_KEY es la del ejemplo: genera una con `openssl rand -hex 32`")
        if "*" in self.origenes_cors:
            raise ValueError("CORS_ORIGINS tiene que nombrar el dominio del frontend")
        if self.paypal_simulado:
            raise ValueError("PAYPAL_SIMULADO no se admite en producción")
        if self.paypal_client_id and "sandbox" in self.paypal_api_url:
            raise ValueError("PAYPAL_API_URL es la de pruebas: en producción es https://api-m.paypal.com")
        return self

    @model_validator(mode="after")
    def _horario_legible(self) -> Self:
        if any(desde >= hasta for desde, hasta in self.horario):
            raise ValueError("cada franja tiene que acabar después de empezar")
        if desconocidos := set(self._nombres_cerrados()) - set(SEMANA):
            raise ValueError(f"días que no existen: {', '.join(desconocidos)}")
        return self

    @property
    def origenes_cors(self) -> list[str]:
        return [origen.strip() for origen in self.cors_origins.split(",") if origen.strip()]

    @cached_property
    def zona(self) -> ZoneInfo:
        return ZoneInfo(self.zona_horaria)

    @cached_property
    def horario(self) -> list[tuple[time, time]]:
        """Las franjas de entrega de un día, de la primera a la última."""
        pares = [franja.strip().split("-") for franja in self.franjas.split(",")]
        return sorted((time.fromisoformat(desde), time.fromisoformat(hasta)) for desde, hasta in pares)

    def _nombres_cerrados(self) -> list[str]:
        return [dia.strip().lower() for dia in self.dias_cerrados.split(",") if dia.strip()]

    @cached_property
    def cerrados(self) -> frozenset[int]:
        """Los días de la semana sin entregas; el lunes es el 0."""
        return frozenset(SEMANA.index(dia) for dia in self._nombres_cerrados())


@lru_cache
def ajustes() -> Ajustes:
    return Ajustes()
