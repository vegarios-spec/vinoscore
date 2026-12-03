"""Esquemas de entrada y salida de la API (Pydantic)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .catalogos import CLAVES_OTROS
from .variables import NOMBRES_VARIABLES

NOTA_RAZONES = (
    "Las razones son una explicación aproximada: indican en qué se parece o se "
    "aleja el lote de un vino bueno típico, no son un cálculo exacto del modelo."
)

Decision = Literal["Premium", "Mandar a cata", "Estándar"]


Etapa = Literal["vendimia", "fermentacion", "malolactica", "crianza", "filtrado", "embotellado"]
Estado = Literal["vendimia", "fermentacion", "malolactica", "crianza", "filtrado", "embotellado",
                 "vendido"]
TipoVino = Literal["tinto", "blanco", "rosado"]
Destino = Literal["reserva", "consumo_fresco"]


def _num(default=None, **kw):
    return Field(default=default, allow_inf_nan=False, **kw)


def _texto(maximo: int):
    return Field(default=None, max_length=maximo)


class AnalisisIn(BaseModel):
    """Captura de la enóloga. Los nombres de los análisis coinciden con el modelo.

    Las 11 variables del modelo son opcionales: si faltan, el análisis se guarda igual y queda
    "sin evaluación". Hace falta al menos un valor.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    # Cuál lote: por su nombre, o por su código de trazabilidad (por ejemplo, leído del QR).
    # Si el lote no existe, se crea con la identidad de abajo y recibe su código solo.
    codigo: str | None = Field(default=None, min_length=1, max_length=60, description="Nombre del lote")
    codigo_trazabilidad: str | None = Field(default=None, max_length=40,
                                            description="Código de trazabilidad de un lote que ya existe")
    tanque: str = Field(default="", max_length=60)
    capturado_por: str = Field(default="", max_length=80)
    id_cliente: str | None = Field(default=None, max_length=64,
                                   description="Evita duplicados al sincronizar sin conexión")
    fecha: datetime | None = Field(default=None, description="Si se capturó sin conexión")

    # Identidad: solo se usa al crear el lote (si ya existe, manda la que tiene).
    variedad: str | None = _texto(60)
    anada: int | None = Field(default=None, ge=1990, le=2100)
    melga: str | None = _texto(20)
    region: str | None = _texto(80)
    tipo_vino: TipoVino | None = None
    estilo: str | None = _texto(60)
    # Etapa en que se tomó la muestra.
    etapa: Etapa | None = None

    fixed_acidity: float | None = _num(ge=0, le=100)
    volatile_acidity: float | None = _num(ge=0, le=100)
    citric_acid: float | None = _num(ge=0, le=100)
    residual_sugar: float | None = _num(ge=0, le=1000)
    chlorides: float | None = _num(ge=0, le=100)
    free_sulfur_dioxide: float | None = _num(ge=0, le=2000)
    total_sulfur_dioxide: float | None = _num(ge=0, le=2000)
    density: float | None = _num(gt=0.5, lt=2.0)
    pH: float | None = _num(gt=0, lt=14)
    sulphates: float | None = _num(ge=0, le=100)
    alcohol: float | None = _num(ge=0, le=100)

    # Otros análisis (opcionales; el modelo no los usa).
    acidez_total: float | None = _num(ge=0, le=50)
    glucosa_fructosa: float | None = _num(ge=0, le=500)
    acido_malico: float | None = _num(ge=0, le=20)
    acido_lactico: float | None = _num(ge=0, le=20)
    glicerol: float | None = _num(ge=0, le=50)
    temperatura_muestra: float | None = _num(ge=-10, le=60)

    @model_validator(mode="after")
    def _al_menos_un_valor(self):
        if not self.valores() and not self.otros():
            raise ValueError("Captura al menos un análisis.")
        return self

    def valores(self) -> dict[str, float]:
        """Las variables del modelo que sí vienen en la captura."""
        return {n: getattr(self, n) for n in NOMBRES_VARIABLES if getattr(self, n) is not None}

    def otros(self) -> dict[str, float]:
        return {n: getattr(self, n) for n in CLAVES_OTROS if getattr(self, n) is not None}


class Razon(BaseModel):
    variable: str
    nombre: str
    valor: float
    nivel: str
    efecto: str
    texto: str


class ResultadoEvaluacion(BaseModel):
    lote_id: int
    analisis_id: int
    codigo: str
    codigo_trazabilidad: str
    tanque: str
    evaluado: bool
    probabilidad: float | None
    semaforo: str | None
    etiqueta: str | None
    razones: list[Razon]
    advertencias: list[str]
    faltantes: list[str] = Field(description="Claves de las variables del modelo que no se capturaron")
    faltantes_nombres: list[str]
    mensaje_evaluacion: str | None = Field(
        description='"Sin evaluación: faltan X variables del modelo" cuando no se pudo evaluar')
    version_modelo: str | None
    nota: str = NOTA_RAZONES


class DecisionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    lote_id: int
    decision: Decision
    quien: str = Field(default="", max_length=80)
    comentario: str = Field(default="", max_length=1000)


class DecisionOut(BaseModel):
    id: int
    lote_id: int
    decision: str
    quien: str
    fecha: datetime
    comentario: str
    version_modelo: str | None = None


class LoteIn(BaseModel):
    """Alta de un lote con su identidad. El código de trazabilidad se genera solo."""

    model_config = ConfigDict(str_strip_whitespace=True)

    codigo: str | None = Field(default=None, min_length=1, max_length=60,
                               description="Nombre del lote; si se omite, es el código de trazabilidad")
    tanque: str = Field(default="", max_length=60)
    variedad: str | None = _texto(60)
    anada: int | None = Field(default=None, ge=1990, le=2100)
    melga: str | None = _texto(20)
    region: str | None = _texto(80)
    tipo_vino: TipoVino | None = None
    estilo: str | None = _texto(60)
    destino_propuesto: Destino | None = None
    etapa: Etapa | None = None
    responsable: str = Field(default="", max_length=80)
    fecha: datetime | None = None


class LotePatch(BaseModel):
    """Datos del lote que sí se pueden corregir. El código y la variedad/añada de origen, no."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    tanque: str | None = Field(default=None, max_length=60)
    region: str | None = _texto(80)
    tipo_vino: TipoVino | None = None
    estilo: str | None = _texto(60)
    destino_propuesto: Destino | None = None
    estado: Estado | None = None
    melga: str | None = Field(default=None, max_length=20, description="Código de una parcela que ya existe")


class LoteResumen(BaseModel):
    id: int
    codigo: str
    codigo_trazabilidad: str
    tanque: str
    fecha: datetime
    es_demo: bool
    capturado_por: str
    variedad: str | None
    anada: int | None
    tipo_vino: str | None
    estado: str | None
    analisis_id: int | None
    probabilidad: float | None
    semaforo: str | None
    etiqueta: str | None
    mensaje_evaluacion: str | None
    decision_actual: str | None


class ItemTiempo(BaseModel):
    """Una línea de la historia del lote: proceso, análisis, cata, almacenamiento o decisión."""

    tipo: Literal["proceso", "analisis", "cata", "almacenamiento", "decision"]
    fecha: datetime
    titulo: str
    detalle: str = ""
    semaforo: str | None = None
    datos: dict = Field(default_factory=dict)


class LoteFicha(LoteResumen):
    region: str | None
    estilo: str | None
    destino_propuesto: str | None
    melga: str | None
    valores: dict[str, float]
    otros: dict[str, float]
    faltantes: list[str]
    razones: list[Razon]
    advertencias: list[str]
    version_modelo: str | None
    analisis_fecha: datetime | None
    decisiones: list[DecisionOut]
    linea_tiempo: list[ItemTiempo]
    nota: str = NOTA_RAZONES


class EventoIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    etapa: Etapa
    fecha: datetime | None = None
    recipiente: str = Field(default="", max_length=60, description="Tanque o barrica")
    responsable: str = Field(default="", max_length=80)
    notas: str = Field(default="", max_length=1000)


class EventoOut(BaseModel):
    id: int
    lote_id: int
    etapa: str
    fecha: datetime
    recipiente: str
    responsable: str
    notas: str


_Atributo = Annotated[int | None, Field(default=None, ge=1, le=5)]


class CataIn(BaseModel):
    """Cata de la enóloga: 9 atributos de 1 a 5 y una calificación global de 0 a 10."""

    model_config = ConfigDict(str_strip_whitespace=True)

    lote_id: int | None = None
    codigo: str | None = Field(default=None, min_length=1, max_length=60,
                               description="Nombre o código de trazabilidad del lote")
    id_cliente: str | None = Field(default=None, max_length=64)
    fecha: datetime | None = None
    catador: str = Field(default="", max_length=80)
    etapa: Etapa | None = None
    color: _Atributo = None
    limpidez: _Atributo = None
    aroma: _Atributo = None
    defectos: _Atributo = None  # 1 sin defectos, 5 defectos muy marcados
    acidez: _Atributo = None
    dulzor: _Atributo = None
    tanino: _Atributo = None
    cuerpo: _Atributo = None
    persistencia: _Atributo = None
    calificacion_global: float = Field(ge=0, le=10, allow_inf_nan=False)
    notas: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def _un_lote(self):
        if self.lote_id is None and not self.codigo:
            raise ValueError("Indica el lote: su id, su nombre o su código de trazabilidad.")
        return self


class CataOut(BaseModel):
    id: int
    lote_id: int
    codigo: str
    codigo_trazabilidad: str
    fecha: datetime
    catador: str
    etapa: str | None
    atributos: dict[str, int | None]
    calificacion_global: float
    notas: str


class AlmacenamientoIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    fecha: datetime | None = None
    temperatura: float | None = _num(ge=-30, le=60)
    luz: str | None = _texto(40)
    oxigeno_disuelto: float | None = _num(ge=0, le=100)
    tipo_cierre: str | None = _texto(60)
    notas: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def _algo_que_guardar(self):
        if self.temperatura is None and not self.luz and self.oxigeno_disuelto is None                 and not self.tipo_cierre:
            raise ValueError("Captura al menos un dato de almacenamiento.")
        return self


class AlmacenamientoOut(BaseModel):
    id: int
    lote_id: int
    fecha: datetime
    temperatura: float | None
    luz: str | None
    oxigeno_disuelto: float | None
    tipo_cierre: str | None
    notas: str


class ParcelaIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    codigo: str = Field(min_length=1, max_length=20, description="Código de la melga, ej. M03")
    hectareas: float | None = _num(gt=0, le=10000)
    valle: str | None = _texto(60)
    tipo_suelo: str | None = _texto(80)
    variedad: str | None = _texto(60)
    anio_plantacion: int | None = Field(default=None, ge=1900, le=2100)
    notas: str = Field(default="", max_length=1000)


class ParcelaOut(ParcelaIn):
    id: int


class CampaniaIn(BaseModel):
    """Datos del viñedo en una añada. Todo opcional."""

    model_config = ConfigDict(str_strip_whitespace=True)

    riego_horas: float | None = _num(ge=0, le=100000)
    derecho_agua: str | None = _texto(120)
    temperatura_media: float | None = _num(ge=-30, le=60)
    viento: str | None = _texto(120)
    fertilizante: str | None = _texto(200)
    fungicidas: str | None = _texto(200)
    notas: str = Field(default="", max_length=1000)


class CampaniaOut(CampaniaIn):
    id: int
    parcela_id: int
    anada: int


class ConfiguracionIO(BaseModel):
    umbral_activo: float = Field(gt=0, le=1)
    costo_falso_premium: float = _num(ge=0, le=1e9)
    costo_bueno_perdido: float = _num(ge=0, le=1e9)
    actualizado_por: str = Field(default="", max_length=80)


class ConfiguracionOut(ConfiguracionIO):
    actualizado: datetime


class SimularIn(BaseModel):
    """Valores modificados. Si se da `lote_id`, se parte de su último análisis."""

    lote_id: int | None = None
    valores: dict[str, float] = Field(default_factory=dict)

    @field_validator("valores")
    @classmethod
    def _solo_conocidos(cls, v: dict[str, float]):
        desconocidos = [k for k in v if k not in NOMBRES_VARIABLES]
        if desconocidos:
            raise ValueError(f"Variables desconocidas: {', '.join(desconocidos)}")
        return v


class SimularOut(BaseModel):
    probabilidad: float
    semaforo: str
    etiqueta: str
    probabilidad_original: float | None
    cambio: float | None
    razones: list[Razon]
    advertencias: list[str]
    valores: dict[str, float]


class ResumenOut(BaseModel):
    desde: date
    lotes_semana: int
    verdes: int
    amarillos: int
    rojos: int
    sin_decision: int
    umbral_activo: float
