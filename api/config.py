"""Configuración de la API (lee variables de entorno / archivo .env)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

# Para pasar a PostgreSQL basta con cambiar esta variable, por ejemplo:
#   DATABASE_URL=postgresql+psycopg://usuario:clave@servidor:5432/vinoscore
def normalizar_url_bd(url: str) -> str:
    """Acepta la cadena tal como la da Supabase (postgresql://… o postgres://…) y la deja lista
    para el controlador psycopg 3, que es el que viene en requirements.txt."""
    url = url.strip()
    for viejo in ("postgresql://", "postgres://"):
        if url.startswith(viejo):
            return "postgresql+psycopg://" + url[len(viejo):]
    return url


DATABASE_URL = normalizar_url_bd(
    os.getenv("DATABASE_URL") or f"sqlite:///{(RAIZ / 'vinoscore.db').as_posix()}")

RUTA_MODELO = Path(os.getenv("MODELO_PATH", RAIZ / "modelo" / "vinoscore_rf.joblib"))
RUTA_METRICAS = Path(os.getenv("METRICAS_PATH", RAIZ / "modelo" / "metricas.json"))

# Orígenes permitidos para CORS (separados por coma).
CORS_ORIGINS = [
    o.strip().rstrip("/")  # "https://x.vercel.app/" nunca coincide con el origen real: se quita la diagonal
    for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if o.strip()
]

# Valores iniciales de la configuración (solo de ejemplo; Sergio los cambia).
UMBRAL_INICIAL = float(os.getenv("UMBRAL_INICIAL", "0.5"))
COSTO_FALSO_PREMIUM_INICIAL = float(os.getenv("COSTO_FALSO_PREMIUM_INICIAL", "500"))
COSTO_BUENO_PERDIDO_INICIAL = float(os.getenv("COSTO_BUENO_PERDIDO_INICIAL", "1500"))

# Límite inferior fijo del semáforo amarillo.
LIMITE_AMARILLO = 0.3

# ---------------------------------------------------------------- trazabilidad
# Código de trazabilidad de cada lote. Sergio todavía no confirma cómo nombra sus lotes,
# por eso todo esto se puede cambiar sin tocar el código (ver docs/modelo_datos.md).
#   {valle}-{anada}-{variedad}-{melga}-{n}  ->  TUL-27-MAL-M03-001
# {n} (el consecutivo) es obligatorio y va al final; las demás partes se pueden quitar o reordenar.
TRAZ_FORMATO = os.getenv("TRAZ_FORMATO", "{valle}-{anada}-{variedad}-{melga}-{n}")
TRAZ_VALLE = os.getenv("TRAZ_VALLE", "TUL").strip().upper()           # código de valle de los lotes nuevos
TRAZ_REGION = os.getenv("TRAZ_REGION", "Valle del Tulum").strip()     # región de los lotes nuevos
TRAZ_ANCHO_N = int(os.getenv("TRAZ_ANCHO_N", "3"))                    # dígitos del consecutivo
TRAZ_VARIEDADES = os.getenv("TRAZ_VARIEDADES", "")                    # JSON: {"Malbec": "MAL", ...}

# ----------------------------------------------------------- inicio de sesión
# "off": sin inicio de sesión (computadora local y pruebas): todos son el dueño y se ve todo.
# "supabase": cada petición trae el JWT de Supabase Auth y la API lo valida (api/auth.py).
# Sin SUPABASE_URL el modo es "off". En producción (ENTORNO=produccion) "off" no se permite.
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET", "").strip()   # solo proyectos con la clave HS256 antigua
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()  # solo para /usuarios (admin)
AUTH_MODE = os.getenv("AUTH_MODE", "supabase" if SUPABASE_URL else "off").strip().lower()
ENTORNO = os.getenv("ENTORNO", "local").strip().lower()  # "produccion" en el hosting
