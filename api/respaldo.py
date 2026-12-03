"""Respaldo manual: guarda cada tabla de la base de datos en un CSV, dentro de una carpeta con la fecha.

El plan gratuito de Supabase NO hace respaldos automáticos, así que este es el plan B (hazlo cada
semana y antes de la presentación). No necesita instalar herramientas de PostgreSQL.

Uso (con DATABASE_URL de la nube en el archivo .env):
    python -m api.respaldo                 # crea respaldos/AAAA-MM-DD_HHMM/
    python -m api.respaldo --carpeta D:/respaldos

La carpeta contiene datos reales de la bodega: guárdala en un lugar privado (nunca en el repositorio;
"respaldos/" ya está en .gitignore).
"""
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import inspect

from . import config
from .db import engine


def respaldar(carpeta: Path) -> Path:
    destino = carpeta / datetime.now().strftime("%Y-%m-%d_%H%M")
    destino.mkdir(parents=True, exist_ok=True)
    tablas = [t for t in inspect(engine).get_table_names() if t != "alembic_version"]
    for t in tablas:
        pd.read_sql_table(t, engine).to_csv(destino / f"{t}.csv", index=False, encoding="utf-8-sig")
    return destino


def main() -> None:
    p = argparse.ArgumentParser(description="Respaldo de la base de datos de VinoScore en CSV.")
    p.add_argument("--carpeta", type=Path, default=config.RAIZ / "respaldos")
    a = p.parse_args()
    d = respaldar(a.carpeta)
    print(f"Listo: respaldo en {d}")


if __name__ == "__main__":
    main()
