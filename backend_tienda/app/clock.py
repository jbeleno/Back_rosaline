from datetime import datetime, timezone


def utcnow() -> datetime:
    """Current UTC time without tzinfo, matching the TIMESTAMP columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
