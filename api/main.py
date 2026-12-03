"""API de VinoScore (FastAPI).

Correr desde la raíz del proyecto:
    uvicorn api.main:app --reload
Documentación interactiva: http://localhost:8000/docs
"""
from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from . import auth, catalogos as cat, config, servicio_lotes as sl, servicio_modelo as sm, trazabilidad as traz
from .auth import Usuario, requiere
from .db import get_db
from .migraciones import preparar_base
from .models import (
    Almacenamiento, Analisis, CampaniaVinedo, Cata, Configuracion, Decision, EventoProceso, Lote,
    Parcela, Prediccion, ahora,
)
from .perilla import calcular_perilla
from .schemas import (
    AlmacenamientoIn,
    AlmacenamientoOut,
    AnalisisIn,
    CampaniaIn,
    CampaniaOut,
    CataIn,
    CataOut,
    ConfiguracionIO,
    ConfiguracionOut,
    DecisionIn,
    DecisionOut,
    EventoIn,
    EventoOut,
    LoteFicha,
    LoteIn,
    LotePatch,
    LoteResumen,
    ParcelaIn,
    ParcelaOut,
    ResultadoEvaluacion,
    ResumenOut,
    SimularIn,
    SimularOut,
)
from .usuarios import router as router_usuarios
from .variables import NOMBRES_VARIABLES, VARIABLES


@asynccontextmanager
async def lifespan(app: FastAPI):
    traz.validar_configuracion()  # falla pronto si TRAZ_FORMATO está mal escrito
    auth.validar_configuracion()  # falla pronto si falta algo para validar sesiones
    preparar_base()  # migraciones de Alembic
    sm.cargar_modelo()  # falla pronto y con mensaje claro si falta el modelo
    sm.cargar_metricas()
    yield


app = FastAPI(
    title="VinoScore API",
    description="Estima si un caldo de vino blanco es prometedor (calidad 7 o más) "
                "a partir de 11 análisis fisicoquímicos.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def error_de_validacion(_request, exc: RequestValidationError):
    """422 con mensajes cortos. No repite el valor recibido: un NaN o un infinito
    no se pueden escribir en JSON y harían fallar la propia respuesta de error."""
    detalle = [{"campo": ".".join(str(x) for x in e["loc"] if x != "body"), "mensaje": e["msg"]}
               for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": detalle})


app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------- utilidades
def obtener_config(db: Session, demo: bool = False) -> Configuracion:
    """La regla de decisión: fila 1 para datos reales, fila 2 para el modo demostración."""
    id_fila = 2 if demo else 1
    cfg = db.get(Configuracion, id_fila)
    if cfg is None:
        cfg = Configuracion(
            id=id_fila,
            umbral_activo=config.UMBRAL_INICIAL,
            costo_falso_premium=config.COSTO_FALSO_PREMIUM_INICIAL,
            costo_bueno_perdido=config.COSTO_BUENO_PERDIDO_INICIAL,
        )
        db.add(cfg)
        db.commit()
    return cfg


def _opciones_lote():
    return (
        selectinload(Lote.analisis).selectinload(Analisis.prediccion),
        selectinload(Lote.decisiones),
        selectinload(Lote.eventos),
        selectinload(Lote.catas),
        selectinload(Lote.almacenamientos),
        selectinload(Lote.parcela),
    )


def _ver(u: Usuario, lote: Lote) -> Lote:
    """El lote, si esta persona puede verlo. Si no, es como si no existiera (404, no 403)."""
    if not auth.puede_ver_lote(u, lote.es_demo, lote.usuario_id):
        raise HTTPException(404, "No existe ese lote.")
    return lote


def _alcance(q, u: Usuario):
    """Solo los lotes que esta persona puede ver (mismas reglas que las políticas RLS)."""
    if u.local:
        return q
    q = q.where(Lote.es_demo.is_(u.demo))
    if u.rol == "enologa" and not u.demo:
        q = q.where(Lote.usuario_id == u.id)
    return q


def _lote_o_404(db: Session, lote_id: int, u: Usuario) -> Lote:
    lote = db.scalars(
        select(Lote).where(Lote.id == lote_id).options(*_opciones_lote())
    ).first()
    if lote is None:
        raise HTTPException(404, "No existe ese lote.")
    return _ver(u, lote)


def _ficha(db: Session, lote: Lote, u: Usuario) -> dict:
    return sl.ficha_lote(lote, obtener_config(db, u.demo).umbral_activo)


def _sin_demo(u: Usuario) -> None:
    """Los datos del viñedo son reales: el modo demostración no los toca."""
    if u.demo:
        raise HTTPException(403, "Los datos del viñedo no están disponibles en el modo demostración.")


def _fecha_local(fecha: datetime | None) -> datetime:
    """Capturas sin conexión llegan con zona horaria: se pasan a la hora local de la bodega."""
    fecha = fecha or ahora()
    if fecha.tzinfo is not None:
        fecha = fecha.astimezone().replace(tzinfo=None, microsecond=0)
    return fecha


# --------------------------------------------------------------------- datos
@app.get("/salud", tags=["general"])
def salud(base: bool = False, db: Session = Depends(get_db)):
    """Para el ping de "mantener despierto". Con ?base=1 también toca la base de datos (así el plan
    gratuito de Supabase cuenta actividad y no la pausa por inactividad)."""
    if base:
        try:
            db.execute(text("SELECT 1"))
        except Exception as e:
            raise HTTPException(503, "La base de datos no responde.") from e
    return {"estado": "ok", "version_modelo": sm.version_modelo()}


@app.get("/yo", tags=["general"])
def yo(u: Usuario = Depends(auth.usuario_actual)):
    """Quién es la persona con sesión iniciada y qué rol tiene (la web lo usa para armar sus pantallas)."""
    return {
        "id": u.id, "nombre": u.etiqueta, "correo": u.correo, "rol": u.rol, "demo": u.demo,
        "con_sesion": not u.local,
        "puede": {
            "capturar": u.local or u.rol in auth.CAPTURAR,
            "decidir": u.local or u.rol in auth.DECIDIR,
            "administrar": u.local or u.rol in auth.ADMINISTRAR,
        },
    }


@app.get("/variables", tags=["general"])
def variables():
    """Los 11 análisis: nombre, unidad, orden de captura y rango normal."""
    rangos = sm.cargar_metricas()["rangos_normales"]
    return [{**v, "rango_normal": [rangos[v["clave"]]["p1"], rangos[v["clave"]]["p99"]],
             "rango_dato": [rangos[v["clave"]]["min"], rangos[v["clave"]]["max"]]}
            for v in VARIABLES]


@app.get("/metricas", tags=["general"])
def metricas():
    m = sm.cargar_metricas()
    return {k: m[k] for k in ("version_modelo", "n_vinos", "n_buenos", "n_prueba",
                              "metricas", "importancia_variables")}


@app.get("/catalogos", tags=["general"])
def catalogos():
    """Listas para armar las pantallas: etapas, tipos de vino, atributos de la cata, otros análisis,
    variedades conocidas y cómo se ve el código de trazabilidad."""
    return {
        "etapas": [{"clave": c, "nombre": cat.NOMBRE_ETAPA[c]} for c in cat.ETAPAS],
        "estados": [{"clave": c, "nombre": cat.NOMBRE_ETAPA[c]} for c in cat.ESTADOS],
        "tipos_vino": list(cat.TIPOS_VINO),
        "destinos": [{"clave": c, "nombre": cat.NOMBRE_DESTINO[c]} for c in cat.DESTINOS],
        "atributos_cata": cat.ATRIBUTOS_CATA,
        "otros_analisis": cat.OTROS_ANALISIS,
        "variedades": [{"nombre": n, "abreviatura": cat.abreviatura_variedad(n), "tipo_vino": t}
                       for n, (_a, t) in cat.VARIEDADES.items()],
        "trazabilidad": {
            "formato": config.TRAZ_FORMATO,
            "ejemplo": traz.ejemplo(),
            "valle": config.TRAZ_VALLE,
            "region": config.TRAZ_REGION,
        },
    }


# ------------------------------------------------------------------ análisis
@app.post("/analisis", response_model=ResultadoEvaluacion, status_code=201, tags=["lotes"])
def crear_analisis(datos: AnalisisIn, db: Session = Depends(get_db),
                   u: Usuario = Depends(requiere(*auth.CAPTURAR))):
    """Guarda el análisis y, si trae las 11 variables del modelo, lo evalúa.

    Si faltan variables, el análisis se guarda igual y la respuesta dice "Sin evaluación: faltan X
    variables del modelo"; nunca se inventan valores. Si el lote no existe, se crea con su
    identidad y su código de trazabilidad.
    """
    # Idempotencia: si la app reintenta una captura ya guardada, se devuelve la misma.
    cfg = obtener_config(db, u.demo)
    if datos.id_cliente:
        previo = db.scalars(select(Analisis).where(Analisis.id_cliente == datos.id_cliente)).first()
        if previo is not None:
            _ver(u, previo.lote)
            return _resultado(previo, cfg.umbral_activo)

    quien = auth.quien(u, datos.capturado_por)
    valores = datos.valores()
    fecha = _fecha_local(datos.fecha)
    lote = sl.buscar_lote(db, codigo=datos.codigo, trazabilidad=datos.codigo_trazabilidad)
    if lote is not None and not auth.puede_ver_lote(u, lote.es_demo, lote.usuario_id):
        if datos.codigo_trazabilidad:
            raise HTTPException(404, "No existe ese lote.")
        raise HTTPException(409, "Ya existe un lote con ese nombre. Usa otro código.")
    evaluacion = sm.evaluar(valores, cfg.umbral_activo) if len(valores) == len(NOMBRES_VARIABLES) else None
    creado: list[Analisis] = []

    def construir(db: Session) -> list:
        creado.clear()
        nuevos: list = []
        destino = lote
        if destino is None:
            destino = sl.nuevo_lote(
                db, codigo=datos.codigo, tanque=datos.tanque, variedad=datos.variedad,
                anada=datos.anada, melga=datos.melga, region=datos.region, tipo_vino=datos.tipo_vino,
                estilo=datos.estilo, destino=None, etapa=datos.etapa,
                responsable=quien, fecha=fecha, **_origen(u))
            nuevos.append(destino)
        else:
            if datos.tanque and not destino.tanque:
                destino.tanque = datos.tanque
            sl.avanzar_etapa(destino, datos.etapa, fecha, quien)
        analisis = Analisis(
            lote=destino, id_cliente=datos.id_cliente, capturado_por=quien, usuario_id=_uid(u),
            fecha=fecha, etapa=datos.etapa, **valores, **datos.otros(),
        )
        if evaluacion is not None:
            analisis.prediccion = Prediccion(
                probabilidad=evaluacion["probabilidad"],
                semaforo=evaluacion["semaforo"],
                umbral_usado=cfg.umbral_activo,
                razones=evaluacion["razones"],
                advertencias=evaluacion["advertencias"],
                version_modelo=evaluacion["version_modelo"],
            )
        creado.append(analisis)
        nuevos.append(analisis)
        return nuevos

    try:
        sl.guardar_con_codigo(db, construir)
    except IntegrityError as e:
        detalle = str(e.orig).lower()
        if "id_cliente" in detalle:  # dos envíos de la misma captura a la vez
            previo = db.scalars(select(Analisis).where(Analisis.id_cliente == datos.id_cliente)).first()
            if previo is not None:
                return _resultado(previo, cfg.umbral_activo)
        raise HTTPException(409, "Ya existe un lote con ese nombre. Intenta de nuevo.") from e
    return _resultado(creado[0], cfg.umbral_activo)


def _uid(u: Usuario) -> str | None:
    return None if u.local else u.id


def _origen(u: Usuario) -> dict:
    """Con quién y en qué entorno nace un lote nuevo."""
    return {"es_demo": u.demo and not u.local, "usuario_id": _uid(u), "usar_parcelas": not u.demo}


def _resultado(analisis: Analisis, umbral: float) -> dict:
    pred = analisis.prediccion
    faltan = analisis.faltantes()
    sem = sm.semaforo(pred.probabilidad, umbral) if pred else None
    return {
        "lote_id": analisis.lote_id,
        "analisis_id": analisis.id,
        "codigo": analisis.lote.codigo,
        "codigo_trazabilidad": analisis.lote.codigo_trazabilidad,
        "tanque": analisis.lote.tanque,
        "evaluado": pred is not None,
        "probabilidad": pred.probabilidad if pred else None,
        "semaforo": sem,
        "etiqueta": sm.etiqueta(sem) if sem else None,
        "razones": pred.razones if pred else [],
        "advertencias": pred.advertencias if pred else sm.advertencias(analisis.valores()),
        "faltantes": faltan,
        "faltantes_nombres": sl.nombres_de(faltan),
        "mensaje_evaluacion": None if pred else sl.texto_faltantes(len(faltan)),
        "version_modelo": pred.version_modelo if pred else None,
    }


# --------------------------------------------------------------------- lotes
def _fin_de_dia(d: date) -> datetime:
    return datetime.combine(d, datetime.min.time()) + timedelta(days=1)


@app.get("/lotes", response_model=list[LoteResumen], tags=["lotes"])
def listar_lotes(
    desde: date | None = Query(None, description="Fecha inicial (incluida)"),
    hasta: date | None = Query(None, description="Fecha final (incluida)"),
    tanque: str | None = None,
    capturado_por: str | None = None,
    semaforo: str | None = Query(None, pattern="^(verde|amarillo|rojo)$"),
    orden: str = Query("probabilidad", pattern="^(probabilidad|fecha)$"),
    limite: int = Query(500, ge=1, le=5000),
    db: Session = Depends(get_db),
    u: Usuario = Depends(requiere(*auth.LEER)),
):
    """Lotes ordenados por probabilidad (de mayor a menor); los que no tienen evaluación, al final.
    Cada persona recibe solo los que le corresponden (la enóloga, los suyos; datos reales o DEMO
    según su cuenta)."""
    umbral = obtener_config(db, u.demo).umbral_activo
    q = _alcance(select(Lote).options(*_opciones_lote()), u)
    if desde:
        q = q.where(Lote.fecha >= datetime.combine(desde, datetime.min.time()))
    if hasta:
        q = q.where(Lote.fecha < _fin_de_dia(hasta))
    if tanque:
        q = q.where(func.lower(Lote.tanque) == tanque.lower())
    filas = [sl.resumen_lote(lote, umbral) for lote in db.scalars(q).all()]
    if capturado_por and u.local:
        # "Enóloga" también encuentra "Enóloga (demo)". Con sesión no hace falta: la API ya filtra por cuenta.
        filas = [f for f in filas if f["capturado_por"].lower().startswith(capturado_por.lower())]
    if semaforo:
        filas = [f for f in filas if f["semaforo"] == semaforo]
    if orden == "fecha":
        filas.sort(key=lambda f: f["fecha"], reverse=True)
    else:
        filas.sort(key=lambda f: (f["probabilidad"] is None, -(f["probabilidad"] or 0)))
    return filas[:limite]


@app.post("/lotes", response_model=LoteFicha, status_code=201, tags=["lotes"])
def crear_lote(datos: LoteIn, db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.CAPTURAR))):
    """Da de alta un lote (sin análisis todavía). El código de trazabilidad se genera solo."""
    if datos.codigo and sl.lote_por_nombre(db, datos.codigo) is not None:
        raise HTTPException(409, "Ya existe un lote con ese nombre.")
    fecha = _fecha_local(datos.fecha)
    creado: list[Lote] = []

    def construir(db: Session) -> list:
        creado.clear()
        lote = sl.nuevo_lote(
            db, codigo=datos.codigo, tanque=datos.tanque, variedad=datos.variedad, anada=datos.anada,
            melga=datos.melga, region=datos.region, tipo_vino=datos.tipo_vino, estilo=datos.estilo,
            destino=datos.destino_propuesto, etapa=datos.etapa,
            responsable=auth.quien(u, datos.responsable), fecha=fecha, **_origen(u))
        creado.append(lote)
        return [lote]

    try:
        sl.guardar_con_codigo(db, construir)
    except IntegrityError as e:
        raise HTTPException(409, "Ya existe un lote con ese nombre.") from e
    return _ficha(db, _lote_o_404(db, creado[0].id, u), u)


@app.get("/lotes/trazabilidad/{codigo}", response_model=LoteFicha, tags=["lotes"])
def lote_por_trazabilidad(codigo: str, db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.LEER))):
    """Busca un lote por su código de trazabilidad (422 si no tiene el formato, 404 si no existe)."""
    lote = sl.lote_por_trazabilidad(db, codigo)
    return _ficha(db, _lote_o_404(db, lote.id, u), u)


@app.get("/lotes/{lote_id}", response_model=LoteFicha, tags=["lotes"])
def ficha_lote(lote_id: int, db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.LEER))):
    """Todo sobre el lote: identidad, evaluación vigente y su línea de tiempo (proceso, análisis,
    catas, almacenamiento y decisiones, en orden)."""
    return _ficha(db, _lote_o_404(db, lote_id, u), u)


@app.patch("/lotes/{lote_id}", response_model=LoteFicha, tags=["lotes"])
def corregir_lote(lote_id: int, datos: LotePatch, db: Session = Depends(get_db),
                  u: Usuario = Depends(requiere(*auth.CAPTURAR))):
    """Cambia datos del lote (estado, destino propuesto, estilo...). El código no se puede cambiar."""
    lote = _lote_o_404(db, lote_id, u)
    cambios = datos.model_dump(exclude_unset=True)
    melga = cambios.pop("melga", None)
    if melga is not None:
        parcela = None if u.demo else sl.parcela_de(db, melga)
        if parcela is None:
            raise HTTPException(404, f"No existe la melga {melga}. Créala primero en /parcelas.")
        lote.parcela = parcela
    for campo, valor in cambios.items():
        setattr(lote, campo, valor)
    db.commit()
    return _ficha(db, _lote_o_404(db, lote_id, u), u)


@app.get("/resumen", response_model=ResumenOut, tags=["lotes"])
def resumen(db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.LEER))):
    """Tarjetas del tablero: lotes de los últimos 7 días por color de semáforo."""
    umbral = obtener_config(db, u.demo).umbral_activo
    desde = date.today() - timedelta(days=6)
    q = _alcance(select(Lote).where(Lote.fecha >= datetime.combine(desde, datetime.min.time())).options(
        *_opciones_lote()), u)
    filas = [sl.resumen_lote(lote, umbral) for lote in db.scalars(q).all()]
    cuenta = lambda s: sum(1 for f in filas if f["semaforo"] == s)  # noqa: E731
    return {
        "desde": desde,
        "lotes_semana": len(filas),
        "verdes": cuenta("verde"),
        "amarillos": cuenta("amarillo"),
        "rojos": cuenta("rojo"),
        "sin_decision": sum(1 for f in filas if f["decision_actual"] is None),
        "umbral_activo": umbral,
    }


# ------------------------------------------------------- historia del lote
@app.post("/lotes/{lote_id}/eventos", response_model=EventoOut, status_code=201, tags=["historia del lote"])
def crear_evento(lote_id: int, datos: EventoIn, db: Session = Depends(get_db),
                 u: Usuario = Depends(requiere(*auth.CAPTURAR))):
    """Anota una etapa del proceso (fermentación, crianza, embotellado...)."""
    lote = _lote_o_404(db, lote_id, u)
    fecha = _fecha_local(datos.fecha)
    mas_reciente = max((e.fecha for e in lote.eventos), default=None)
    evento = EventoProceso(lote_id=lote.id, etapa=datos.etapa, fecha=fecha, recipiente=datos.recipiente,
                           responsable=auth.quien(u, datos.responsable), notas=datos.notas)
    db.add(evento)
    # El estado del lote es el de su etapa más reciente: un evento viejo no lo hace retroceder.
    if mas_reciente is None or fecha >= mas_reciente:
        lote.estado = datos.etapa
    db.commit()
    return evento


@app.post("/lotes/{lote_id}/almacenamiento", response_model=AlmacenamientoOut, status_code=201,
          tags=["historia del lote"])
def crear_almacenamiento(lote_id: int, datos: AlmacenamientoIn, db: Session = Depends(get_db),
                         u: Usuario = Depends(requiere(*auth.CAPTURAR))):
    lote = _lote_o_404(db, lote_id, u)
    registro = Almacenamiento(
        lote_id=lote.id, fecha=_fecha_local(datos.fecha), temperatura=datos.temperatura, luz=datos.luz,
        oxigeno_disuelto=datos.oxigeno_disuelto, tipo_cierre=datos.tipo_cierre, notas=datos.notas)
    db.add(registro)
    db.commit()
    return registro


def _cata_out(cata: Cata) -> dict:
    return {
        "id": cata.id, "lote_id": cata.lote_id, "codigo": cata.lote.codigo,
        "codigo_trazabilidad": cata.lote.codigo_trazabilidad, "fecha": cata.fecha,
        "catador": cata.catador, "etapa": cata.etapa, "atributos": cata.atributos(),
        "calificacion_global": cata.calificacion_global, "notas": cata.notas,
    }


@app.post("/catas", response_model=CataOut, status_code=201, tags=["historia del lote"])
def crear_cata(datos: CataIn, db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.CAPTURAR))):
    """Registra la cata de un lote: 9 atributos de 1 a 5 y la calificación global de 0 a 10.

    El lote se indica con su id, su nombre o su código de trazabilidad (por ejemplo, el del QR).
    """
    if datos.id_cliente:
        previa = db.scalars(select(Cata).where(Cata.id_cliente == datos.id_cliente)).first()
        if previa is not None:
            _ver(u, previa.lote)
            return _cata_out(previa)
    lote = _ver(u, sl.lote_o_404(db, lote_id=datos.lote_id, codigo=datos.codigo))
    cata = Cata(
        lote_id=lote.id, id_cliente=datos.id_cliente, fecha=_fecha_local(datos.fecha),
        catador=auth.quien(u, datos.catador), usuario_id=_uid(u),
        etapa=datos.etapa, calificacion_global=datos.calificacion_global, notas=datos.notas,
        **{a: getattr(datos, a) for a in cat.CLAVES_CATA},
    )
    db.add(cata)
    try:
        db.commit()
    except IntegrityError:  # el mismo envío llegó dos veces a la vez
        db.rollback()
        previa = db.scalars(select(Cata).where(Cata.id_cliente == datos.id_cliente)).first()
        if previa is None:
            raise
        return _cata_out(previa)
    return _cata_out(cata)


@app.get("/lotes/{lote_id}/catas", response_model=list[CataOut], tags=["historia del lote"])
def listar_catas(lote_id: int, db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.LEER))):
    return [_cata_out(c) for c in _lote_o_404(db, lote_id, u).catas]


# ----------------------------------------------------------- parcelas y viñedo
def _parcela_o_404(db: Session, parcela_id: int) -> Parcela:
    parcela = db.get(Parcela, parcela_id)
    if parcela is None:
        raise HTTPException(404, "No existe esa parcela.")
    return parcela


def _codigo_melga(texto: str) -> str:
    """Código normalizado de una melga (M3 -> M03). M00 queda reservado para "sin melga"."""
    codigo = traz.parte_melga(texto)
    if codigo == "M00":
        raise HTTPException(422, "El código de la melga no es válido. Ejemplo: M03 (M00 significa sin melga).")
    return codigo


@app.get("/parcelas", response_model=list[ParcelaOut], tags=["viñedo"])
def listar_parcelas(db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.LEER))):
    if u.demo:
        return []
    return db.scalars(select(Parcela).order_by(Parcela.codigo)).all()


@app.post("/parcelas", response_model=ParcelaOut, status_code=201, tags=["viñedo"])
def crear_parcela(datos: ParcelaIn, db: Session = Depends(get_db),
                  u: Usuario = Depends(requiere(*auth.ESCRIBIR_PARCELAS))):
    _sin_demo(u)
    codigo = _codigo_melga(datos.codigo)
    if sl.parcela_de(db, codigo) is not None:
        raise HTTPException(409, f"Ya existe la melga {codigo}.")
    parcela = Parcela(**{**datos.model_dump(), "codigo": codigo})
    db.add(parcela)
    db.commit()
    return parcela


@app.put("/parcelas/{parcela_id}", response_model=ParcelaOut, tags=["viñedo"])
def actualizar_parcela(parcela_id: int, datos: ParcelaIn, db: Session = Depends(get_db),
                       u: Usuario = Depends(requiere(*auth.ESCRIBIR_PARCELAS))):
    _sin_demo(u)
    parcela = _parcela_o_404(db, parcela_id)
    codigo = _codigo_melga(datos.codigo)
    otra = sl.parcela_de(db, codigo)
    if otra is not None and otra.id != parcela.id:
        raise HTTPException(409, f"Ya existe la melga {codigo}.")
    for campo, valor in {**datos.model_dump(), "codigo": codigo}.items():
        setattr(parcela, campo, valor)
    db.commit()
    return parcela


@app.get("/parcelas/{parcela_id}/campanias", response_model=list[CampaniaOut], tags=["viñedo"])
def listar_campanias(parcela_id: int, db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.LEER))):
    _sin_demo(u)
    return _parcela_o_404(db, parcela_id).campanias


@app.put("/parcelas/{parcela_id}/campanias/{anada}", response_model=CampaniaOut, tags=["viñedo"])
def guardar_campania(parcela_id: int, anada: int, datos: CampaniaIn, db: Session = Depends(get_db),
                     u: Usuario = Depends(requiere(*auth.ESCRIBIR_PARCELAS))):
    """Crea o reemplaza los datos del viñedo de una añada."""
    _sin_demo(u)
    if not 1990 <= anada <= 2100:
        raise HTTPException(422, "La añada debe ser un año entre 1990 y 2100.")
    parcela = _parcela_o_404(db, parcela_id)
    campania = next((c for c in parcela.campanias if c.anada == anada), None)
    if campania is None:
        campania = CampaniaVinedo(parcela_id=parcela.id, anada=anada)
        db.add(campania)
    for campo, valor in datos.model_dump().items():
        setattr(campania, campo, valor)
    db.commit()
    return campania


# ----------------------------------------------------------------- decisiones
@app.post("/decisiones", response_model=DecisionOut, status_code=201, tags=["decisiones"])
def crear_decision(datos: DecisionIn, db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.DECIDIR))):
    lote = db.scalars(select(Lote).where(Lote.id == datos.lote_id).options(*_opciones_lote())).first()
    if lote is None:
        raise HTTPException(404, "No existe ese lote.")
    _ver(u, lote)
    # Se anota la versión del modelo de la evaluación que Sergio tenía a la vista (si hay una).
    evaluado = sl.analisis_evaluado(lote)
    version = evaluado.prediccion.version_modelo if evaluado else None
    dec = Decision(lote_id=lote.id, decision=datos.decision, quien=auth.quien(u, datos.quien),
                   usuario_id=_uid(u), comentario=datos.comentario, version_modelo=version)
    db.add(dec)
    db.commit()
    return dec


# -------------------------------------------------------------- configuración
@app.get("/configuracion", response_model=ConfiguracionOut, tags=["configuración"])
def leer_configuracion(db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.LEER))):
    return obtener_config(db, u.demo)


@app.put("/configuracion", response_model=ConfiguracionOut, tags=["configuración"])
def guardar_configuracion(datos: ConfiguracionIO, db: Session = Depends(get_db),
                          u: Usuario = Depends(requiere(*auth.DECIDIR))):
    cfg = obtener_config(db, u.demo)
    cfg.umbral_activo = datos.umbral_activo
    cfg.costo_falso_premium = datos.costo_falso_premium
    cfg.costo_bueno_perdido = datos.costo_bueno_perdido
    cfg.actualizado_por = auth.quien(u, datos.actualizado_por)
    cfg.actualizado = ahora()
    db.commit()
    return cfg


@app.get("/perilla", tags=["configuración"])
def perilla(
    costo_falso_premium: float | None = Query(None, ge=0, description="Si se omite, usa el guardado"),
    costo_bueno_perdido: float | None = Query(None, ge=0, description="Si se omite, usa el guardado"),
    db: Session = Depends(get_db),
    u: Usuario = Depends(requiere(*auth.LEER)),
):
    """Costo esperado de cada umbral y recomendación del más barato."""
    cfg = obtener_config(db, u.demo)
    c_fp = cfg.costo_falso_premium if costo_falso_premium is None else costo_falso_premium
    c_fn = cfg.costo_bueno_perdido if costo_bueno_perdido is None else costo_bueno_perdido
    resultado = calcular_perilla(sm.cargar_metricas()["umbrales"], c_fp, c_fn)
    resultado["umbral_activo"] = cfg.umbral_activo
    resultado["nota"] = (
        "Se calcula con los 1,188 vinos de prueba del modelo (no con los lotes de la bodega). "
        "Es una guía para decidir, no una garantía."
    )
    return resultado


# ------------------------------------------------------------------ simulador
@app.post("/simular", response_model=SimularOut, tags=["lotes"])
def simular(datos: SimularIn, db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.LEER))):
    """Nueva probabilidad con valores modificados. No guarda nada."""
    umbral = obtener_config(db, u.demo).umbral_activo
    base: dict[str, float] = {}
    original = None
    if datos.lote_id is not None:
        lote = _lote_o_404(db, datos.lote_id, u)
        evaluado = sl.analisis_evaluado(lote)
        if evaluado is None:
            raise HTTPException(422, "Ese lote todavía no tiene un análisis completo para simular.")
        base = evaluado.valores()
        original = evaluado.prediccion.probabilidad
    valores = {**base, **datos.valores}
    faltan = [n for n in NOMBRES_VARIABLES if n not in valores]
    if faltan:
        raise HTTPException(422, f"Faltan valores: {', '.join(faltan)}")
    r = sm.evaluar(valores, umbral)
    return {
        "probabilidad": r["probabilidad"],
        "semaforo": r["semaforo"],
        "etiqueta": r["etiqueta"],
        "probabilidad_original": original,
        "cambio": None if original is None else r["probabilidad"] - original,
        "razones": r["razones"],
        "advertencias": r["advertencias"],
        "valores": valores,
    }


# ------------------------------------------------------------------ exportar
@app.get("/exportar.csv", tags=["lotes"])
def exportar_csv(db: Session = Depends(get_db), u: Usuario = Depends(requiere(*auth.LEER))):
    """Lotes y decisiones en CSV (abre directo en Excel)."""
    umbral = obtener_config(db, u.demo).umbral_activo
    lotes = db.scalars(_alcance(select(Lote).order_by(Lote.fecha.desc()).options(*_opciones_lote()), u)).all()
    salida = io.StringIO()
    w = csv.writer(salida)
    w.writerow(
        ["Lote", "Código de trazabilidad", "Tanque", "Fecha", "Datos de demostración", "Variedad",
         "Añada", "Tipo de vino", "Región", "Estado", "Destino propuesto"]
        + [f"{v['nombre']} ({v['unidad']})" if v["unidad"] else v["nombre"] for v in VARIABLES]
        + ["Probabilidad", "Semáforo", "Resultado", "Aviso de evaluación", "Calificación de la última cata",
           "Decisión", "Decidió", "Fecha de decisión", "Comentario", "Versión del modelo en la decisión"]
    )
    for lote in lotes:
        evaluado = sl.analisis_evaluado(lote)
        ult = evaluado or (lote.analisis[-1] if lote.analisis else None)
        pred = evaluado.prediccion if evaluado else None
        sem = sm.semaforo(pred.probabilidad, umbral) if pred else ""
        dec = lote.decisiones[-1] if lote.decisiones else None
        cata = lote.catas[-1] if lote.catas else None
        valores = ult.valores() if ult else {}
        w.writerow(
            [lote.codigo, lote.codigo_trazabilidad, lote.tanque, lote.fecha.strftime("%Y-%m-%d %H:%M"),
             "Sí" if lote.es_demo else "No", lote.variedad or "", lote.anada or "", lote.tipo_vino or "",
             lote.region or "", cat.NOMBRE_ETAPA.get(lote.estado or "", ""),
             cat.NOMBRE_DESTINO.get(lote.destino_propuesto or "", "")]
            + [valores.get(v["clave"], "") for v in VARIABLES]
            + [f"{pred.probabilidad:.3f}" if pred else "", sem,
               sm.etiqueta(sem) if sem else "", sl.mensaje_evaluacion(lote) or "",
               cata.calificacion_global if cata else "",
               dec.decision if dec else "", dec.quien if dec else "",
               dec.fecha.strftime("%Y-%m-%d %H:%M") if dec else "",
               dec.comentario if dec else "", (dec.version_modelo or "") if dec else ""]
        )
    contenido = "﻿" + salida.getvalue()  # BOM para que Excel respete los acentos
    return Response(
        contenido,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="vinoscore_lotes.csv"'},
    )


app.include_router(router_usuarios)


# --------------------------------------------- web ya compilada (modo un solo servicio)
_dist = config.RAIZ / "web" / "dist"
if _dist.exists():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")
