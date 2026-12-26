from logging.config import fileConfig

from sqlalchemy import create_engine, pool

from alembic import context
from app.modelos import Base
from app.nucleo.ajustes import ajustes

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def migrar_sin_conexion() -> None:
    """`alembic upgrade head --sql`: escribe el SQL sin conectarse."""
    context.configure(
        url=ajustes().database_url,
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def migrar() -> None:
    motor = create_engine(ajustes().database_url, poolclass=pool.NullPool)
    with motor.connect() as conexion:
        context.configure(connection=conexion, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    migrar_sin_conexion()
else:
    migrar()
