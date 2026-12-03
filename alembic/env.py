"""Entorno de Alembic: usa la misma base de datos y los mismos modelos que la API."""
from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from api import config as ajustes
from api import models  # noqa: F401  (registra las tablas en Base.metadata)
from api.db import Base

config = context.config
# Cuando la API ejecuta las migraciones por código no se toca la configuración de logs.
if config.config_file_name and config.attributes.get("configure_logging", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _url() -> str:
    return config.get_main_option("sqlalchemy.url") or ajustes.DATABASE_URL


def _configurar(conexion) -> None:
    context.configure(
        connection=conexion,
        target_metadata=target_metadata,
        compare_type=True,
        render_as_batch=True,  # SQLite no puede alterar columnas: Alembic recrea la tabla
    )


def run_migrations_offline() -> None:
    context.configure(
        url=_url(), target_metadata=target_metadata, literal_binds=True,
        dialect_opts={"paramstyle": "named"}, render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # La API (y las pruebas) pasan su propia conexión; desde la terminal se crea una.
    conexion = config.attributes.get("connection")
    if conexion is not None:
        _configurar(conexion)
        with context.begin_transaction():
            context.run_migrations()
        return
    motor = create_engine(_url(), poolclass=pool.NullPool)
    with motor.connect() as conexion:
        _configurar(conexion)
        with context.begin_transaction():
            context.run_migrations()
    motor.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
