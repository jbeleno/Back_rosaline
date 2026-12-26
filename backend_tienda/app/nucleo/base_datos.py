"""Motor, sesión y clase base de las tablas."""

from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, ClassVar

from fastapi import Depends, Request
from sqlalchemy import TIMESTAMP, Numeric, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .ajustes import ajustes


class Base(DeclarativeBase):
    type_annotation_map: ClassVar = {datetime: TIMESTAMP(timezone=True), Decimal: Numeric(12, 2)}


def uno_de(columna: str, valores: type[StrEnum]) -> str:
    """El CHECK que limita una columna a los valores de una enumeración."""
    return f"{columna} IN ({', '.join(repr(valor.value) for valor in valores)})"


engine = create_engine(
    ajustes().database_url,
    pool_pre_ping=True,
    pool_size=ajustes().db_pool_size,
    max_overflow=ajustes().db_max_overflow,
    pool_timeout=ajustes().db_pool_timeout,
    pool_recycle=ajustes().db_pool_recycle,
    # Si falla una consulta, sus parámetros no van al registro: son datos de quien compra
    hide_parameters=True,
)
SessionLocal = sessionmaker(bind=engine)


def get_db(peticion: Request) -> Iterator[Session]:
    with SessionLocal() as db:
        # `autoria` lo pasa a la transacción para que quede en la auditoría
        db.info["ip"] = peticion.client.host if peticion.client else ""
        db.info["endpoint"] = f"{peticion.method} {peticion.url.path}"[:255]
        yield db


# `function`: la conexión se devuelve antes de responder, no después de enviar los correos
Sesion = Annotated[Session, Depends(get_db, scope="function")]


def de_uno_en_uno(db: Session, *cosas: str) -> None:
    """Hasta acabar la transacción, nadie más pasa de aquí con alguna de estas mismas cosas."""
    for cosa in cosas:
        db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(cosa, 0))))
