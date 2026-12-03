"""Ejecuta las migraciones de Alembic al arrancar, y reconoce bases de datos anteriores.

Hasta antes de Alembic, las tablas se creaban con `create_all()`. Una base así (por ejemplo
la del prototipo, con sus lotes) no tiene la tabla `alembic_version`; en lugar de fallar o
recrearla, se le marca la versión que le corresponde y se actualiza sin perder datos.
"""
from __future__ import annotations

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from . import db
from .config import RAIZ

REVISION_INICIAL = "0001_esquema_inicial"


def _configuracion(conexion) -> Config:
    cfg = Config(str(RAIZ / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "alembic"))
    cfg.attributes["connection"] = conexion
    cfg.attributes["configure_logging"] = False
    return cfg


def preparar_base(engine: Engine | None = None) -> None:
    """Deja la base en la versión más reciente (la crea si no existe)."""
    engine = engine or db.engine
    with engine.begin() as conexion:
        cfg = _configuracion(conexion)
        insp = inspect(conexion)
        tablas = set(insp.get_table_names())
        if "alembic_version" not in tablas and "lotes" in tablas:
            # Base creada sin Alembic: ¿es la anterior a la ampliación o ya tiene todo?
            columnas = {c["name"] for c in insp.get_columns("lotes")}
            command.stamp(cfg, "head" if "codigo_trazabilidad" in columnas else REVISION_INICIAL)
        command.upgrade(cfg, "head")
