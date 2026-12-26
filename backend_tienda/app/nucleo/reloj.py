from datetime import UTC, date, datetime

from .ajustes import ajustes


def ahora() -> datetime:
    return datetime.now(UTC)


def ahora_en_la_tienda() -> datetime:
    return datetime.now(ajustes().zona)


def hoy_en_la_tienda() -> date:
    return ahora_en_la_tienda().date()
