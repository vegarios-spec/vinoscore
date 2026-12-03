"""Lógica de los lotes: evaluación vigente, resumen, ficha, línea de tiempo, alta y búsqueda."""
from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import catalogos as cat, config, servicio_modelo as sm, trazabilidad as traz
from .models import Analisis, EventoProceso, Lote, Parcela, ahora
from .variables import NOMBRES_VARIABLES, POR_CLAVE

INTENTOS_CODIGO = 8


# ------------------------------------------------------------ evaluación vigente
def texto_faltantes(n: int) -> str:
    if n == 1:
        return "Sin evaluación: falta 1 variable del modelo"
    return f"Sin evaluación: faltan {n} variables del modelo"


def nombres_de(claves: list[str]) -> list[str]:
    return [POR_CLAVE[c]["nombre"] for c in claves]


def analisis_evaluado(lote: Lote) -> Analisis | None:
    """El último análisis que se pudo evaluar (los incompletos no tienen predicción)."""
    for a in reversed(lote.analisis):
        if a.prediccion is not None:
            return a
    return None


def mensaje_evaluacion(lote: Lote) -> str | None:
    """None si el lote tiene evaluación; si no, por qué no."""
    if analisis_evaluado(lote) is not None:
        return None
    if not lote.analisis:
        return "Sin evaluación: todavía no tiene análisis"
    return texto_faltantes(len(lote.analisis[-1].faltantes()))


def resumen_lote(lote: Lote, umbral: float) -> dict:
    ultimo = lote.analisis[-1] if lote.analisis else None
    ev = analisis_evaluado(lote)
    pred = ev.prediccion if ev else None
    sem = sm.semaforo(pred.probabilidad, umbral) if pred else None
    return {
        "id": lote.id,
        "codigo": lote.codigo,
        "codigo_trazabilidad": lote.codigo_trazabilidad,
        "tanque": lote.tanque,
        "fecha": lote.fecha,
        "es_demo": lote.es_demo,
        "capturado_por": ultimo.capturado_por if ultimo else "",
        "variedad": lote.variedad,
        "anada": lote.anada,
        "tipo_vino": lote.tipo_vino,
        "estado": lote.estado,
        "analisis_id": ev.id if ev else None,
        "probabilidad": pred.probabilidad if pred else None,
        "semaforo": sem,
        "etiqueta": sm.etiqueta(sem) if sem else None,
        "mensaje_evaluacion": mensaje_evaluacion(lote),
        "decision_actual": lote.decisiones[-1].decision if lote.decisiones else None,
    }


# --------------------------------------------------------------- línea de tiempo
_ORDEN_TIPO = {"proceso": 0, "analisis": 1, "cata": 2, "almacenamiento": 3, "decision": 4}


def _num(v: float, decimales: int = 2) -> str:
    """7.0 -> "7", 7.5 -> "7.5": sin ceros de más."""
    return f"{round(v, decimales):g}"


def linea_de_tiempo(lote: Lote, umbral: float) -> list[dict]:
    items: list[tuple[datetime, int, int, dict]] = []

    def agregar(tipo: str, fecha: datetime, ident: int, **campos):
        items.append((fecha, _ORDEN_TIPO[tipo], ident, {"tipo": tipo, "fecha": fecha, **campos}))

    for e in lote.eventos:
        detalle = " · ".join(x for x in (e.recipiente, e.responsable and f"Responsable: {e.responsable}",
                                         e.notas) if x)
        agregar("proceso", e.fecha, e.id, titulo=cat.NOMBRE_ETAPA.get(e.etapa, e.etapa), detalle=detalle,
                datos={"etapa": e.etapa, "recipiente": e.recipiente})

    for a in lote.analisis:
        faltan = a.faltantes()
        pred = a.prediccion
        titulo = "Análisis" + (f" en {cat.NOMBRE_ETAPA[a.etapa].lower()}" if a.etapa else "")
        if pred is not None:
            sem = sm.semaforo(pred.probabilidad, umbral)
            detalle = f"{round(pred.probabilidad * 100)} %, {sm.etiqueta(sem)}"
        else:
            sem = None
            detalle = texto_faltantes(len(faltan))
        capturados = len(NOMBRES_VARIABLES) - len(faltan)
        extra = len(a.otros())
        detalle += f" · {capturados} de {len(NOMBRES_VARIABLES)} variables del modelo"
        if extra:
            detalle += f" y {extra} {'otro análisis' if extra == 1 else 'otros análisis'}"
        agregar("analisis", a.fecha, a.id, titulo=titulo, detalle=detalle, semaforo=sem,
                datos={"evaluado": pred is not None, "faltantes": faltan, "capturado_por": a.capturado_por})

    for c in lote.catas:
        attrs = " · ".join(f"{x['nombre']} {getattr(c, x['clave'])}" for x in cat.ATRIBUTOS_CATA
                           if getattr(c, x["clave"]) is not None)
        detalle = " · ".join(x for x in (c.catador and f"Catador: {c.catador}", attrs, c.notas) if x)
        agregar("cata", c.fecha, c.id, titulo=f"Cata: {_num(c.calificacion_global, 1)} de 10",
                detalle=detalle, datos={"calificacion_global": c.calificacion_global,
                                        "atributos": c.atributos(), "catador": c.catador})

    for al in lote.almacenamientos:
        partes = []
        if al.temperatura is not None:
            partes.append(f"Temperatura {_num(al.temperatura, 1)} °C")
        if al.luz:
            partes.append(f"Luz: {al.luz}")
        if al.oxigeno_disuelto is not None:
            partes.append(f"Oxígeno disuelto {_num(al.oxigeno_disuelto, 2)} mg/L")
        if al.tipo_cierre:
            partes.append(f"Cierre: {al.tipo_cierre}")
        if al.notas:
            partes.append(al.notas)
        agregar("almacenamiento", al.fecha, al.id, titulo="Almacenamiento", detalle=" · ".join(partes),
                datos={})

    for d in lote.decisiones:
        detalle = " · ".join(x for x in (d.quien and f"Decidió: {d.quien}", d.comentario and f"“{d.comentario}”",
                                         d.version_modelo and f"Modelo {d.version_modelo}") if x)
        agregar("decision", d.fecha, d.id, titulo=f"Decisión: {d.decision}", detalle=detalle,
                datos={"decision": d.decision, "version_modelo": d.version_modelo})

    items.sort(key=lambda t: (t[0], t[1], t[2]))
    return [t[3] for t in items]


def ficha_lote(lote: Lote, umbral: float) -> dict:
    base = resumen_lote(lote, umbral)
    ev = analisis_evaluado(lote)
    usado = ev or (lote.analisis[-1] if lote.analisis else None)
    pred = ev.prediccion if ev else None
    return {
        **base,
        "region": lote.region,
        "estilo": lote.estilo,
        "destino_propuesto": lote.destino_propuesto,
        "melga": lote.parcela.codigo if lote.parcela else None,
        "valores": usado.valores() if usado else {},
        "otros": usado.otros() if usado else {},
        "faltantes": usado.faltantes() if usado else list(NOMBRES_VARIABLES),
        "razones": pred.razones if pred else [],
        "advertencias": pred.advertencias if pred else [],
        "version_modelo": pred.version_modelo if pred else None,
        "analisis_fecha": ev.fecha if ev else None,
        "decisiones": list(reversed(lote.decisiones)),
        "linea_tiempo": linea_de_tiempo(lote, umbral),
    }


# ------------------------------------------------------------------ búsqueda
def lote_por_id(db: Session, lote_id: int) -> Lote | None:
    return db.get(Lote, lote_id)


def lote_por_trazabilidad(db: Session, texto: str) -> Lote:
    """Busca por código de trazabilidad. Un código que existe se acepta tal cual; si no existe,
    se distingue un código mal escrito (422) de uno bien escrito que no está (404)."""
    codigo = traz.normalizar_codigo(texto)
    lote = db.scalars(select(Lote).where(Lote.codigo_trazabilidad == codigo)).first()
    if lote is not None:
        return lote
    try:
        traz.validar_codigo(texto)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    raise HTTPException(404, f"No existe un lote con el código de trazabilidad {codigo}.")


def lote_por_nombre(db: Session, nombre: str) -> Lote | None:
    return db.scalars(select(Lote).where(func.lower(Lote.codigo) == nombre.strip().lower())).first()


def buscar_lote(db: Session, *, lote_id: int | None = None, codigo: str | None = None,
                trazabilidad: str | None = None) -> Lote | None:
    """El lote que se nombra, o None si solo se dio un nombre que todavía no existe.

    `codigo` puede ser el nombre del lote o su código de trazabilidad (así la enóloga puede
    escribir lo que lea del tanque).
    """
    if lote_id is not None:
        lote = lote_por_id(db, lote_id)
        if lote is None:
            raise HTTPException(404, "No existe ese lote.")
        return lote
    if trazabilidad:
        lote = lote_por_trazabilidad(db, trazabilidad)
        if codigo and codigo.strip().lower() not in (lote.codigo.lower(), lote.codigo_trazabilidad.lower()):
            raise HTTPException(422, "El nombre y el código de trazabilidad no son del mismo lote.")
        return lote
    if codigo:
        lote = lote_por_nombre(db, codigo)
        if lote is None and traz.es_codigo(codigo):
            lote = db.scalars(select(Lote).where(
                Lote.codigo_trazabilidad == traz.normalizar_codigo(codigo))).first()
        return lote
    return None


def lote_o_404(db: Session, **busqueda) -> Lote:
    lote = buscar_lote(db, **busqueda)
    if lote is None:
        raise HTTPException(404, "No existe ese lote.")
    return lote


# ---------------------------------------------------------------------- alta
def parcela_de(db: Session, melga: str | None) -> Parcela | None:
    """La parcela que ya existe con ese código de melga (M3, m03 y "melga 3" son la misma)."""
    if not melga or not melga.strip():
        return None
    buscada = traz.parte_melga(melga)
    for p in db.scalars(select(Parcela)).all():
        if traz.parte_melga(p.codigo) == buscada:
            return p
    return None


def nuevo_lote(db: Session, *, codigo: str | None, tanque: str, variedad: str | None,
               anada: int | None, melga: str | None, region: str | None, tipo_vino: str | None,
               estilo: str | None, destino: str | None, etapa: str | None, responsable: str,
               fecha: datetime, es_demo: bool = False, valle: str | None = None,
               usuario_id: str | None = None, usar_parcelas: bool = True) -> Lote:
    """Arma el lote (sin guardarlo) con su código de trazabilidad y su primer evento de proceso.

    `usar_parcelas=False` (modo demostración): no se enlaza con las melgas reales de la finca."""
    parcela = parcela_de(db, melga) if usar_parcelas else None
    variedad = variedad or (parcela.variedad if parcela else None)
    codigo_traz = traz.siguiente_codigo(
        db, valle=valle, anada=anada, variedad=variedad, melga=melga)
    lote = Lote(
        codigo=codigo or codigo_traz, codigo_trazabilidad=codigo_traz, tanque=tanque, fecha=fecha,
        es_demo=es_demo, usuario_id=usuario_id, variedad=variedad, anada=anada,
        region=region or config.TRAZ_REGION,
        tipo_vino=tipo_vino or cat.tipo_de_variedad(variedad), estilo=estilo,
        parcela=parcela, destino_propuesto=destino, estado=etapa,
    )
    if etapa:
        lote.eventos.append(EventoProceso(
            etapa=etapa, fecha=fecha, recipiente=tanque, responsable=responsable,
            notas="Alta del lote"))
    return lote


def avanzar_etapa(lote: Lote, etapa: str | None, fecha: datetime, responsable: str) -> EventoProceso | None:
    """Si la muestra es de una etapa posterior a la que tiene el lote, el lote avanzó: se anota."""
    if not etapa:
        return None
    actual = cat.ESTADOS.index(lote.estado) if lote.estado in cat.ESTADOS else -1
    if cat.ESTADOS.index(etapa) <= actual:
        return None
    lote.estado = etapa
    evento = EventoProceso(etapa=etapa, fecha=fecha, recipiente=lote.tanque, responsable=responsable,
                           notas="Registrado al capturar un análisis")
    lote.eventos.append(evento)
    return evento


def _consecutivo_ocupado(db: Session, objetos: list) -> bool:
    """¿Alguno de los lotes nuevos pidió un código de trazabilidad que ya existe en la base?"""
    for o in objetos:
        lote = o if isinstance(o, Lote) else getattr(o, "lote", None)
        codigo = getattr(lote, "codigo_trazabilidad", None)
        if codigo and db.scalars(select(Lote.id).where(Lote.codigo_trazabilidad == codigo)).first() is not None:
            return True
    return False


def guardar_con_codigo(db: Session, construir) -> list:
    """Guarda lo que arma `construir(db)`; si dos capturas piden el mismo consecutivo a la vez,
    la restricción única de la base lo detecta y se vuelve a intentar con el siguiente."""
    for _ in range(INTENTOS_CODIGO):
        objetos = construir(db)
        db.add_all(objetos)
        try:
            db.commit()
            return objetos
        except IntegrityError as e:
            db.rollback()
            # El motor reporta solo UNA restricción violada: si el lote usa su código de trazabilidad como
            # nombre, puede avisar de "codigo" en vez de "codigo_trazabilidad". Por eso se comprueba directo.
            if "codigo_trazabilidad" not in str(e.orig).lower() and not _consecutivo_ocupado(db, objetos):
                raise
    raise HTTPException(503, "No se pudo asignar el código de trazabilidad. Intenta de nuevo.")
