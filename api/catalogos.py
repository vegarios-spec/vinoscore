"""Listas fijas del modelo de datos: etapas, tipos de vino, atributos de la cata, variedades.

La API las expone en GET /catalogos y la web las usa para armar sus pantallas.
En la base de datos las etapas se guardan sin acento ("fermentacion"); la web las
muestra con acento ("Fermentación").
"""
from __future__ import annotations

import json
import unicodedata

from . import config

# Orden del proceso: sirve para saber si una etapa va después de otra.
ETAPAS: tuple[str, ...] = (
    "vendimia", "fermentacion", "malolactica", "crianza", "filtrado", "embotellado",
)
# El estado del lote es una etapa, o "vendido" cuando ya salió de la bodega.
ESTADOS: tuple[str, ...] = (*ETAPAS, "vendido")
NOMBRE_ETAPA: dict[str, str] = {
    "vendimia": "Vendimia",
    "fermentacion": "Fermentación",
    "malolactica": "Maloláctica",
    "crianza": "Crianza",
    "filtrado": "Filtrado",
    "embotellado": "Embotellado",
    "vendido": "Vendido",
}
TIPOS_VINO: tuple[str, ...] = ("tinto", "blanco", "rosado")
DESTINOS: tuple[str, ...] = ("reserva", "consumo_fresco")
NOMBRE_DESTINO: dict[str, str] = {"reserva": "Reserva", "consumo_fresco": "Consumo fresco"}

# Atributos de la cata, todos de 1 a 5. En "defectos", 1 es "sin defectos" y 5 "muy marcados".
ATRIBUTOS_CATA: list[dict] = [
    {"clave": "color", "nombre": "Color", "ayuda": "1 pálido o apagado, 5 intenso y bien definido"},
    {"clave": "limpidez", "nombre": "Limpidez", "ayuda": "1 turbio, 5 brillante y limpio"},
    {"clave": "aroma", "nombre": "Aroma", "ayuda": "1 débil o desagradable, 5 intenso y agradable"},
    {"clave": "defectos", "nombre": "Defectos", "ayuda": "1 sin defectos, 5 defectos muy marcados"},
    {"clave": "acidez", "nombre": "Acidez", "ayuda": "1 plano, 5 muy fresco o muy ácido"},
    {"clave": "dulzor", "nombre": "Dulzor", "ayuda": "1 seco, 5 muy dulce"},
    {"clave": "tanino", "nombre": "Tanino", "ayuda": "1 suave, 5 muy marcado o astringente"},
    {"clave": "cuerpo", "nombre": "Cuerpo", "ayuda": "1 ligero, 5 pesado o muy estructurado"},
    {"clave": "persistencia", "nombre": "Persistencia", "ayuda": "1 corta, 5 muy larga"},
]
CLAVES_CATA: tuple[str, ...] = tuple(a["clave"] for a in ATRIBUTOS_CATA)

# Análisis de laboratorio que se guardan pero NO entran al modelo (el modelo usa solo las 11
# de variables.py). Los límites son de plausibilidad, para frenar errores de captura; no son
# "rangos normales" (todavía no hay datos de la finca para definirlos).
OTROS_ANALISIS: list[dict] = [
    {"clave": "acidez_total", "nombre": "Acidez total", "unidad": "g/L", "decimales": 1,
     "min": 0, "max": 50, "ayuda": "Todos los ácidos juntos, expresados como tartárico."},
    {"clave": "glucosa_fructosa", "nombre": "Glucosa y fructosa", "unidad": "g/L", "decimales": 1,
     "min": 0, "max": 500, "ayuda": "Azúcares que fermentan."},
    {"clave": "acido_malico", "nombre": "Ácido málico", "unidad": "g/L", "decimales": 2,
     "min": 0, "max": 20, "ayuda": "Baja durante la fermentación maloláctica."},
    {"clave": "acido_lactico", "nombre": "Ácido láctico", "unidad": "g/L", "decimales": 2,
     "min": 0, "max": 20, "ayuda": "Sube durante la fermentación maloláctica."},
    {"clave": "glicerol", "nombre": "Glicerol", "unidad": "g/L", "decimales": 1,
     "min": 0, "max": 50, "ayuda": "Da sensación de cuerpo."},
    {"clave": "temperatura_muestra", "nombre": "Temperatura de la muestra", "unidad": "°C", "decimales": 1,
     "min": -10, "max": 60, "ayuda": "Temperatura a la que estaba la muestra al medirla."},
]
CLAVES_OTROS: tuple[str, ...] = tuple(o["clave"] for o in OTROS_ANALISIS)


# ----------------------------------------------------------------- variedades
def sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def clave_texto(texto: str) -> str:
    """Minúsculas, sin acentos y con espacios simples: para comparar nombres escritos distinto."""
    return " ".join(sin_acentos(texto).lower().split())


# nombre: (abreviatura de 3 letras, tipo de vino)
VARIEDADES: dict[str, tuple[str, str | None]] = {
    "Malbec": ("MAL", "tinto"),
    "Cabernet Franc": ("CAF", "tinto"),
    "Cabernet Sauvignon": ("CAS", "tinto"),
    "Syrah": ("SYR", "tinto"),
    "Merlot": ("MER", "tinto"),
    "Bonarda": ("BON", "tinto"),
    "Tempranillo": ("TEM", "tinto"),
    "Pinot Noir": ("PIN", "tinto"),
    "Chardonnay": ("CHA", "blanco"),
    "Sauvignon Blanc": ("SAB", "blanco"),
    "Torrontés": ("TOR", "blanco"),
    "Viognier": ("VIO", "blanco"),
    "Chenin": ("CHE", "blanco"),
    "Moscatel de Alejandría": ("MOA", "blanco"),
    "Cereza criolla": ("CCE", None),
}


def _abreviaturas_extra() -> dict[str, str]:
    if not config.TRAZ_VARIEDADES.strip():
        return {}
    try:
        datos = json.loads(config.TRAZ_VARIEDADES)
        return {clave_texto(k): str(v).strip().upper() for k, v in datos.items()}
    except (ValueError, AttributeError) as e:
        raise ValueError(
            'TRAZ_VARIEDADES debe ser un JSON como {"Malbec": "MAL"}.'
        ) from e


def abreviatura_variedad(nombre: str | None) -> str:
    """Tres letras para el código de trazabilidad. Sin variedad: XXX."""
    if not nombre or not nombre.strip():
        return "XXX"
    k = clave_texto(nombre)
    extra = _abreviaturas_extra()
    if k in extra:
        return extra[k]
    for conocida, (abrev, _tipo) in VARIEDADES.items():
        if clave_texto(conocida) == k:
            return abrev
    letras = "".join(c for c in k.upper() if c.isalpha())
    return (letras[:3] or "XXX").ljust(3, "X")


def tipo_de_variedad(nombre: str | None) -> str | None:
    """Tinto, blanco o rosado cuando la variedad es conocida; si no, None (no se inventa)."""
    if not nombre:
        return None
    k = clave_texto(nombre)
    for conocida, (_abrev, tipo) in VARIEDADES.items():
        if clave_texto(conocida) == k:
            return tipo
    return None
