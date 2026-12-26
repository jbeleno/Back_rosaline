from datetime import UTC, datetime


def ahora() -> datetime:
    """Hora UTC sin zona, como las columnas TIMESTAMP."""
    return datetime.now(UTC).replace(tzinfo=None)
