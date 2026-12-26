"""Motor, sesión y clase base de las tablas."""

from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .ajustes import ajustes


class Base(DeclarativeBase):
    pass


def _opciones(url: str) -> dict[str, Any]:
    # SQLite usa un pool que no admite estos parámetros
    if url.startswith("sqlite"):
        return {}
    conf = ajustes()
    return {
        "pool_size": conf.db_pool_size,
        "max_overflow": conf.db_max_overflow,
        "pool_timeout": conf.db_pool_timeout,
        "pool_recycle": conf.db_pool_recycle,
    }


engine = create_engine(ajustes().database_url, pool_pre_ping=True, **_opciones(ajustes().database_url))
SessionLocal = sessionmaker(bind=engine)


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


Sesion = Annotated[Session, Depends(get_db)]
