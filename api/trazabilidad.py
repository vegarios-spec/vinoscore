"""Código de trazabilidad de los lotes: generación, formato y validación.

    TUL-27-MAL-M03-001  =  valle - añada - variedad - melga - consecutivo

El formato se puede cambiar con la variable TRAZ_FORMATO (ver config.py y
docs/modelo_datos.md). Aquí se construye el patrón de validación a partir de ese mismo
formato, así que lo que la API genera y lo que la API acepta nunca se separan.
"""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .catalogos import abreviatura_variedad, sin_acentos

# Cómo luce cada parte del código. Sin guiones adentro: el guion es el separador.
_PATRON_PARTE = {
    "valle": r"[A-Z]{2,4}",
    "anada": r"\d{2}",
    "variedad": r"[A-Z]{2,4}",
    "melga": r"[A-Z0-9]{2,6}",
}
PARTES_VALIDAS = tuple(_PATRON_PARTE)
_SEPARADORES = set("-_.")
_RE_MARCADOR = re.compile(r"\{(\w*)\}")


class FormatoInvalido(ValueError):
    """TRAZ_FORMATO está mal escrito."""


def analizar_formato(formato: str | None = None) -> list[tuple[str, str]]:
    """Convierte "{valle}-{n}" en [("parte","valle"), ("texto","-"), ("parte","n")] y lo valida."""
    formato = config.TRAZ_FORMATO if formato is None else formato
    piezas: list[tuple[str, str]] = []
    pos = 0
    for m in _RE_MARCADOR.finditer(formato):
        if m.start() > pos:
            piezas.append(("texto", formato[pos:m.start()]))
        piezas.append(("parte", m.group(1)))
        pos = m.end()
    if pos < len(formato):
        piezas.append(("texto", formato[pos:]))

    partes = [p for tipo, p in piezas if tipo == "parte"]
    validas = (*PARTES_VALIDAS, "n")
    if any(p not in validas for p in partes):
        raise FormatoInvalido(
            f"TRAZ_FORMATO solo acepta {', '.join('{' + v + '}' for v in validas)}: {formato!r}"
        )
    if len(set(partes)) != len(partes):
        raise FormatoInvalido(f"TRAZ_FORMATO repite una parte: {formato!r}")
    if not piezas or piezas[-1] != ("parte", "n"):
        raise FormatoInvalido(f"TRAZ_FORMATO debe terminar con el consecutivo {{n}}: {formato!r}")
    if len(piezas) < 2 or piezas[-2][0] != "texto":
        raise FormatoInvalido(
            f"TRAZ_FORMATO necesita un separador (por ejemplo un guion) antes de {{n}}: {formato!r}"
        )
    for tipo, valor in piezas:
        if tipo == "texto" and (not valor or not set(valor) <= _SEPARADORES):
            raise FormatoInvalido(
                f"TRAZ_FORMATO solo acepta los separadores - _ . entre las partes: {formato!r}"
            )
    return piezas


def validar_configuracion() -> None:
    """Falla pronto (al arrancar la API) si la configuración de trazabilidad está mal."""
    analizar_formato()
    if not 1 <= config.TRAZ_ANCHO_N <= 6:
        raise FormatoInvalido("TRAZ_ANCHO_N debe estar entre 1 y 6.")
    if not re.fullmatch(_PATRON_PARTE["valle"], config.TRAZ_VALLE):
        raise FormatoInvalido("TRAZ_VALLE debe tener de 2 a 4 letras mayúsculas.")


# ------------------------------------------------------------- partes del código
def parte_anada(anada: int | None) -> str:
    """Los dos últimos dígitos de la añada; 00 si no se conoce."""
    return "00" if anada is None else f"{anada % 100:02d}"


def parte_melga(melga: str | None) -> str:
    """M03 para "melga 3", "M3" o "m03"; M00 si no hay melga."""
    if not melga or not melga.strip():
        return "M00"
    t = "".join(c for c in sin_acentos(melga).upper() if c.isalnum() and c.isascii())
    t = re.sub(r"^MELGA", "", t) or t
    m = re.fullmatch(r"([A-Z]*)(\d+)", t)
    if m:
        letras = (m.group(1) or "M")[:3]
        t = f"{letras}{m.group(2).zfill(2)}"
    t = t[:6]
    return t if re.fullmatch(_PATRON_PARTE["melga"], t) else "M00"


def construir_prefijo(
    *, valle: str | None = None, anada: int | None = None, variedad: str | None = None,
    melga: str | None = None,
) -> str:
    """Todo el código menos el consecutivo, con su separador final: "TUL-27-MAL-M03-"."""
    valores = {
        "valle": (valle or config.TRAZ_VALLE).strip().upper(),
        "anada": parte_anada(anada),
        "variedad": abreviatura_variedad(variedad),
        "melga": parte_melga(melga),
    }
    for nombre, v in valores.items():
        if not re.fullmatch(_PATRON_PARTE[nombre], v):
            raise FormatoInvalido(f"La parte {nombre!r} del código no es válida: {v!r}")
    salida = []
    for tipo, valor in analizar_formato():
        if tipo == "texto":
            salida.append(valor)
        elif valor != "n":
            salida.append(valores[valor])
    return "".join(salida)


def formatear(prefijo: str, n: int) -> str:
    return f"{prefijo}{n:0{config.TRAZ_ANCHO_N}d}"


def siguiente_codigo(
    db: Session, *, valle: str | None = None, anada: int | None = None,
    variedad: str | None = None, melga: str | None = None,
) -> str:
    """El siguiente código libre para esa combinación (el consecutivo cuenta lo ya emitido)."""
    from .models import Lote  # aquí para no crear un ciclo al importar

    prefijo = construir_prefijo(valle=valle, anada=anada, variedad=variedad, melga=melga)
    existentes = db.scalars(
        select(Lote.codigo_trazabilidad).where(
            Lote.codigo_trazabilidad.startswith(prefijo, autoescape=True))
    ).all()
    usados = [int(c[len(prefijo):]) for c in existentes if c[len(prefijo):].isdigit()]
    return formatear(prefijo, max(usados, default=0) + 1)


# --------------------------------------------------------------- validación
def patron_codigo() -> re.Pattern[str]:
    partes = []
    for tipo, valor in analizar_formato():
        if tipo == "texto":
            partes.append(re.escape(valor))
        elif valor == "n":
            partes.append(rf"\d{{{config.TRAZ_ANCHO_N},}}")
        else:
            partes.append(_PATRON_PARTE[valor])
    return re.compile("".join(partes))


def ejemplo() -> str:
    """Un código de ejemplo con el formato vigente, para mensajes y ayudas."""
    return formatear(construir_prefijo(anada=2027, variedad="Malbec", melga="M03"), 1)


def normalizar_codigo(texto: str) -> str:
    """Quita espacios en los extremos y pasa a mayúsculas (así se puede dictar y teclear)."""
    return texto.strip().upper()


def validar_codigo(texto: str) -> str:
    """Devuelve el código normalizado o lanza ValueError con un mensaje corto."""
    codigo = normalizar_codigo(texto)
    if not patron_codigo().fullmatch(codigo):
        raise ValueError(
            f"El código de trazabilidad {texto.strip()!r} no tiene el formato esperado. "
            f"Ejemplo: {ejemplo()}."
        )
    return codigo


def es_codigo(texto: str) -> bool:
    return bool(patron_codigo().fullmatch(normalizar_codigo(texto)))
