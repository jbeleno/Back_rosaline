"""Toda la configuración del servicio sale de aquí: variables de entorno o el `.env` del backend."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]


class Ajustes(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ / ".env", env_ignore_empty=True, extra="ignore")

    environment: Literal["development", "production"] = "development"

    database_url: str
    db_pool_size: int = 10
    db_max_overflow: int = 5
    db_pool_timeout: int = 30
    db_pool_recycle: int = 3600

    secret_key: SecretStr
    access_token_expire_minutes: int = 60

    cors_origins: str = "*"
    frontend_url: str = "http://localhost:3000"

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from_email: str | None = None
    smtp_from_name: str = "Rosaline Bakery"

    paypal_client_id: str | None = None
    paypal_client_secret: SecretStr | None = None
    paypal_api_url: str = "https://api-m.sandbox.paypal.com"

    @property
    def origenes_cors(self) -> list[str]:
        return [origen.strip() for origen in self.cors_origins.split(",") if origen.strip()]


@lru_cache
def ajustes() -> Ajustes:
    return Ajustes()
