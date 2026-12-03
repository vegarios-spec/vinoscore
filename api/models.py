"""Tablas de la base de datos."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .catalogos import CLAVES_OTROS
from .variables import NOMBRES_VARIABLES


def ahora() -> datetime:
    return datetime.now().replace(microsecond=0)


class Parcela(Base):
    """Una melga (parcela de prueba) de la finca."""

    __tablename__ = "parcelas"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True, index=True)  # ej. M03
    hectareas: Mapped[float | None] = mapped_column(Float, nullable=True)
    valle: Mapped[str | None] = mapped_column(String(60), nullable=True)
    tipo_suelo: Mapped[str | None] = mapped_column(String(80), nullable=True)
    variedad: Mapped[str | None] = mapped_column(String(60), nullable=True)  # variedad plantada
    anio_plantacion: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notas: Mapped[str] = mapped_column(Text, default="")

    campanias: Mapped[list["CampaniaVinedo"]] = relationship(
        back_populates="parcela", order_by="CampaniaVinedo.anada", cascade="all, delete-orphan"
    )


class CampaniaVinedo(Base):
    """Cómo fue el año en una parcela (agua, clima, manejo). Todo es opcional."""

    __tablename__ = "campanias_vinedo"
    __table_args__ = (UniqueConstraint("parcela_id", "anada", name="uq_campanias_parcela_anada"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    parcela_id: Mapped[int] = mapped_column(ForeignKey("parcelas.id"), index=True)
    anada: Mapped[int] = mapped_column(Integer)
    riego_horas: Mapped[float | None] = mapped_column(Float, nullable=True)
    derecho_agua: Mapped[str | None] = mapped_column(String(120), nullable=True)
    temperatura_media: Mapped[float | None] = mapped_column(Float, nullable=True)  # °C
    viento: Mapped[str | None] = mapped_column(String(120), nullable=True)
    fertilizante: Mapped[str | None] = mapped_column(String(200), nullable=True)
    fungicidas: Mapped[str | None] = mapped_column(String(200), nullable=True)
    notas: Mapped[str] = mapped_column(Text, default="")

    parcela: Mapped[Parcela] = relationship(back_populates="campanias")


class Lote(Base):
    __tablename__ = "lotes"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    tanque: Mapped[str] = mapped_column(String(60), default="", index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=ahora, index=True)
    es_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    # Quién lo creó (id de su cuenta de Supabase Auth). Sirve para que la enóloga vea solo sus lotes.
    usuario_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)

    # Identidad y trazabilidad (docs/modelo_datos.md)
    codigo_trazabilidad: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    variedad: Mapped[str | None] = mapped_column(String(60), nullable=True)
    anada: Mapped[int | None] = mapped_column(Integer, nullable=True)
    region: Mapped[str | None] = mapped_column(String(80), nullable=True)
    tipo_vino: Mapped[str | None] = mapped_column(String(10), nullable=True)  # tinto, blanco, rosado
    estilo: Mapped[str | None] = mapped_column(String(60), nullable=True)
    parcela_id: Mapped[int | None] = mapped_column(
        ForeignKey("parcelas.id", name="fk_lotes_parcela_id_parcelas"), nullable=True)
    destino_propuesto: Mapped[str | None] = mapped_column(String(20), nullable=True)  # reserva, consumo_fresco
    estado: Mapped[str | None] = mapped_column(String(20), nullable=True)  # vendimia ... vendido

    parcela: Mapped[Parcela | None] = relationship()
    analisis: Mapped[list["Analisis"]] = relationship(
        back_populates="lote", order_by="Analisis.id", cascade="all, delete-orphan"
    )
    decisiones: Mapped[list["Decision"]] = relationship(
        back_populates="lote", order_by="Decision.id", cascade="all, delete-orphan"
    )
    eventos: Mapped[list["EventoProceso"]] = relationship(
        back_populates="lote", order_by="EventoProceso.fecha, EventoProceso.id",
        cascade="all, delete-orphan"
    )
    catas: Mapped[list["Cata"]] = relationship(
        back_populates="lote", order_by="Cata.fecha, Cata.id", cascade="all, delete-orphan"
    )
    almacenamientos: Mapped[list["Almacenamiento"]] = relationship(
        back_populates="lote", order_by="Almacenamiento.fecha, Almacenamiento.id",
        cascade="all, delete-orphan"
    )


class EventoProceso(Base):
    """Una etapa del proceso del lote: así se reconstruye su historia."""

    __tablename__ = "eventos_proceso"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    etapa: Mapped[str] = mapped_column(String(20))
    fecha: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    recipiente: Mapped[str] = mapped_column(String(60), default="")  # tanque o barrica
    responsable: Mapped[str] = mapped_column(String(80), default="")
    notas: Mapped[str] = mapped_column(Text, default="")

    lote: Mapped[Lote] = relationship(back_populates="eventos")


class Analisis(Base):
    __tablename__ = "analisis"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    # Identificador generado por la app para no duplicar capturas al sincronizar.
    id_cliente: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    capturado_por: Mapped[str] = mapped_column(String(80), default="")
    usuario_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    etapa: Mapped[str | None] = mapped_column(String(20), nullable=True)  # etapa en que se tomó la muestra

    # Las 11 variables del modelo. Pueden faltar: el análisis se guarda igual, sin evaluación.
    fixed_acidity: Mapped[float | None] = mapped_column(Float, nullable=True)
    volatile_acidity: Mapped[float | None] = mapped_column(Float, nullable=True)
    citric_acid: Mapped[float | None] = mapped_column(Float, nullable=True)
    residual_sugar: Mapped[float | None] = mapped_column(Float, nullable=True)
    chlorides: Mapped[float | None] = mapped_column(Float, nullable=True)
    free_sulfur_dioxide: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_sulfur_dioxide: Mapped[float | None] = mapped_column(Float, nullable=True)
    density: Mapped[float | None] = mapped_column(Float, nullable=True)
    pH: Mapped[float | None] = mapped_column(Float, nullable=True)
    sulphates: Mapped[float | None] = mapped_column(Float, nullable=True)
    alcohol: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Otros análisis: se guardan, pero el modelo no los usa.
    acidez_total: Mapped[float | None] = mapped_column(Float, nullable=True)
    glucosa_fructosa: Mapped[float | None] = mapped_column(Float, nullable=True)
    acido_malico: Mapped[float | None] = mapped_column(Float, nullable=True)
    acido_lactico: Mapped[float | None] = mapped_column(Float, nullable=True)
    glicerol: Mapped[float | None] = mapped_column(Float, nullable=True)
    temperatura_muestra: Mapped[float | None] = mapped_column(Float, nullable=True)

    lote: Mapped[Lote] = relationship(back_populates="analisis")
    prediccion: Mapped["Prediccion"] = relationship(
        back_populates="analisis", uselist=False, cascade="all, delete-orphan"
    )

    def valores(self) -> dict[str, float]:
        """Las variables del modelo que sí se capturaron (las que faltan no aparecen)."""
        return {n: getattr(self, n) for n in NOMBRES_VARIABLES if getattr(self, n) is not None}

    def faltantes(self) -> list[str]:
        """Claves de las variables del modelo que no se capturaron."""
        return [n for n in NOMBRES_VARIABLES if getattr(self, n) is None]

    def otros(self) -> dict[str, float]:
        return {n: getattr(self, n) for n in CLAVES_OTROS if getattr(self, n) is not None}


class Prediccion(Base):
    __tablename__ = "predicciones"

    id: Mapped[int] = mapped_column(primary_key=True)
    analisis_id: Mapped[int] = mapped_column(ForeignKey("analisis.id"), unique=True)
    probabilidad: Mapped[float] = mapped_column(Float, index=True)
    semaforo: Mapped[str] = mapped_column(String(10))  # semáforo al momento de evaluar
    umbral_usado: Mapped[float] = mapped_column(Float)
    razones: Mapped[list] = mapped_column(JSON)
    advertencias: Mapped[list] = mapped_column(JSON, default=list)
    version_modelo: Mapped[str] = mapped_column(String(40))
    fecha: Mapped[datetime] = mapped_column(DateTime, default=ahora)

    analisis: Mapped[Analisis] = relationship(back_populates="prediccion")


class Decision(Base):
    __tablename__ = "decisiones"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    decision: Mapped[str] = mapped_column(String(30))  # Premium / Mandar a cata / Estándar
    quien: Mapped[str] = mapped_column(String(80), default="")
    usuario_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    comentario: Mapped[str] = mapped_column(Text, default="")
    # Versión del modelo que estaba vigente al decidir (para poder revisar decisiones viejas).
    version_modelo: Mapped[str | None] = mapped_column(String(40), nullable=True)

    lote: Mapped[Lote] = relationship(back_populates="decisiones")


_ATRIBUTOS = ("color", "limpidez", "aroma", "defectos", "acidez", "dulzor", "tanino", "cuerpo",
              "persistencia")


class Cata(Base):
    """Evaluación sensorial de la enóloga. Es la tabla que servirá para reentrenar el modelo."""

    __tablename__ = "catas"
    __table_args__ = (
        *(CheckConstraint(f"{a} IS NULL OR ({a} >= 1 AND {a} <= 5)", name=f"ck_catas_{a}")
          for a in _ATRIBUTOS),
        CheckConstraint("calificacion_global >= 0 AND calificacion_global <= 10",
                        name="ck_catas_calificacion_global"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    id_cliente: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    catador: Mapped[str] = mapped_column(String(80), default="")
    usuario_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    etapa: Mapped[str | None] = mapped_column(String(20), nullable=True)

    color: Mapped[int | None] = mapped_column(Integer, nullable=True)
    limpidez: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aroma: Mapped[int | None] = mapped_column(Integer, nullable=True)
    defectos: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1 sin defectos, 5 muy marcados
    acidez: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dulzor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tanino: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cuerpo: Mapped[int | None] = mapped_column(Integer, nullable=True)
    persistencia: Mapped[int | None] = mapped_column(Integer, nullable=True)
    calificacion_global: Mapped[float] = mapped_column(Float)  # 0 a 10
    notas: Mapped[str] = mapped_column(Text, default="")

    lote: Mapped[Lote] = relationship(back_populates="catas")

    def atributos(self) -> dict[str, int | None]:
        return {a: getattr(self, a) for a in _ATRIBUTOS}


class Almacenamiento(Base):
    """Condiciones en que se guarda el lote (barrica, tanque o botella)."""

    __tablename__ = "almacenamiento"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    temperatura: Mapped[float | None] = mapped_column(Float, nullable=True)  # °C
    luz: Mapped[str | None] = mapped_column(String(40), nullable=True)
    oxigeno_disuelto: Mapped[float | None] = mapped_column(Float, nullable=True)  # mg/L
    tipo_cierre: Mapped[str | None] = mapped_column(String(60), nullable=True)
    notas: Mapped[str] = mapped_column(Text, default="")

    lote: Mapped[Lote] = relationship(back_populates="almacenamientos")


class Configuracion(Base):
    """La regla de decisión activa. Fila 1: datos reales. Fila 2: modo demostración (así lo que
    pruebe el jurado no cambia la regla de Sergio)."""

    __tablename__ = "configuracion"

    id: Mapped[int] = mapped_column(primary_key=True)
    umbral_activo: Mapped[float] = mapped_column(Float)
    costo_falso_premium: Mapped[float] = mapped_column(Float)
    costo_bueno_perdido: Mapped[float] = mapped_column(Float)
    actualizado: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    actualizado_por: Mapped[str] = mapped_column(String(80), default="")
