"""Conexión a la base de datos con SQLAlchemy."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from . import config


class Base(DeclarativeBase):
    pass


def crear_engine(url: str | None = None):
    url = config.normalizar_url_bd(url or config.DATABASE_URL)
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    destino = make_url(url)
    if destino.host not in (None, "", "localhost", "127.0.0.1", "::1") and "sslmode" not in destino.query:
        destino = destino.update_query_dict({"sslmode": "require"})  # la nube siempre con TLS
    return create_engine(
        destino,
        pool_pre_ping=True,   # el plan gratuito cierra conexiones ociosas
        pool_size=3, max_overflow=2, pool_recycle=1500,  # pocas conexiones: el plan gratuito tiene límite
        # Sin sentencias preparadas: así funciona igual con el pooler de Supabase en modo transacción.
        connect_args={"prepare_threshold": None} if "psycopg" in destino.drivername else {},
    )


engine = crear_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def crear_tablas(bind=None) -> None:
    """Crea las tablas directamente desde los modelos, sin migraciones.

    Solo para pruebas rápidas. La API y `sembrar_demo` usan `migraciones.preparar_base()`.
    """
    from . import models  # noqa: F401  (registra las tablas)

    Base.metadata.create_all(bind or engine)
