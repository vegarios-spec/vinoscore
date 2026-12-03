"""Modelo de datos ampliado y código de trazabilidad.

- Tablas nuevas: parcelas, campanias_vinedo, eventos_proceso, catas, almacenamiento.
- lotes: variedad, añada, región, tipo de vino, estilo, parcela, destino propuesto, estado y
  codigo_trazabilidad (único).
- analisis: las 11 columnas del modelo pasan a aceptar vacío (un análisis incompleto se guarda
  sin evaluación); columnas nuevas opcionales: acidez_total, glucosa_fructosa, acido_malico,
  acido_lactico, glicerol, temperatura_muestra y etapa.
- decisiones: version_modelo.

Los datos que ya existían se completan aquí mismo:
- Cada lote recibe su código de trazabilidad. Esta migración no usa la configuración de la
  aplicación (así queda fija aunque el formato cambie después): los lotes de demostración
  quedan como BPU-00-XXX-M00-001 y los demás como SIN-00-XXX-M00-001.
- Los lotes DEMO quedan como "blanco, añada desconocida, región: base pública".
- A cada decisión se le anota la versión del modelo que tenía el lote cuando se decidió.

Revision ID: 0002_modelo_datos_trazabilidad
Revises: 0001_esquema_inicial
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_modelo_datos_trazabilidad"
down_revision = "0001_esquema_inicial"
branch_labels = None
depends_on = None

VARIABLES_MODELO = [
    "fixed_acidity", "volatile_acidity", "citric_acid", "residual_sugar", "chlorides",
    "free_sulfur_dioxide", "total_sulfur_dioxide", "density", "pH", "sulphates", "alcohol",
]
OTROS_ANALISIS = [
    "acidez_total", "glucosa_fructosa", "acido_malico", "acido_lactico", "glicerol",
    "temperatura_muestra",
]
ATRIBUTOS_CATA = [
    "color", "limpidez", "aroma", "defectos", "acidez", "dulzor", "tanino", "cuerpo", "persistencia",
]


def upgrade() -> None:
    # ------------------------------------------------------------ tablas nuevas
    op.create_table(
        "parcelas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("codigo", sa.String(length=20), nullable=False),
        sa.Column("hectareas", sa.Float(), nullable=True),
        sa.Column("valle", sa.String(length=60), nullable=True),
        sa.Column("tipo_suelo", sa.String(length=80), nullable=True),
        sa.Column("variedad", sa.String(length=60), nullable=True),
        sa.Column("anio_plantacion", sa.Integer(), nullable=True),
        sa.Column("notas", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_parcelas_codigo", "parcelas", ["codigo"], unique=True)

    op.create_table(
        "campanias_vinedo",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("parcela_id", sa.Integer(), nullable=False),
        sa.Column("anada", sa.Integer(), nullable=False),
        sa.Column("riego_horas", sa.Float(), nullable=True),
        sa.Column("derecho_agua", sa.String(length=120), nullable=True),
        sa.Column("temperatura_media", sa.Float(), nullable=True),
        sa.Column("viento", sa.String(length=120), nullable=True),
        sa.Column("fertilizante", sa.String(length=200), nullable=True),
        sa.Column("fungicidas", sa.String(length=200), nullable=True),
        sa.Column("notas", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["parcela_id"], ["parcelas.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("parcela_id", "anada", name="uq_campanias_parcela_anada"),
    )
    op.create_index("ix_campanias_vinedo_parcela_id", "campanias_vinedo", ["parcela_id"], unique=False)

    op.create_table(
        "eventos_proceso",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lote_id", sa.Integer(), nullable=False),
        sa.Column("etapa", sa.String(length=20), nullable=False),
        sa.Column("fecha", sa.DateTime(), nullable=False),
        sa.Column("recipiente", sa.String(length=60), nullable=False),
        sa.Column("responsable", sa.String(length=80), nullable=False),
        sa.Column("notas", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_eventos_proceso_lote_id", "eventos_proceso", ["lote_id"], unique=False)

    op.create_table(
        "catas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lote_id", sa.Integer(), nullable=False),
        sa.Column("id_cliente", sa.String(length=64), nullable=True),
        sa.Column("fecha", sa.DateTime(), nullable=False),
        sa.Column("catador", sa.String(length=80), nullable=False),
        sa.Column("etapa", sa.String(length=20), nullable=True),
        *[sa.Column(a, sa.Integer(), nullable=True) for a in ATRIBUTOS_CATA],
        sa.Column("calificacion_global", sa.Float(), nullable=False),
        sa.Column("notas", sa.Text(), nullable=False),
        *[sa.CheckConstraint(f"{a} IS NULL OR ({a} >= 1 AND {a} <= 5)", name=f"ck_catas_{a}")
          for a in ATRIBUTOS_CATA],
        sa.CheckConstraint("calificacion_global >= 0 AND calificacion_global <= 10",
                           name="ck_catas_calificacion_global"),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id_cliente"),
    )
    op.create_index("ix_catas_lote_id", "catas", ["lote_id"], unique=False)

    op.create_table(
        "almacenamiento",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lote_id", sa.Integer(), nullable=False),
        sa.Column("fecha", sa.DateTime(), nullable=False),
        sa.Column("temperatura", sa.Float(), nullable=True),
        sa.Column("luz", sa.String(length=40), nullable=True),
        sa.Column("oxigeno_disuelto", sa.Float(), nullable=True),
        sa.Column("tipo_cierre", sa.String(length=60), nullable=True),
        sa.Column("notas", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_almacenamiento_lote_id", "almacenamiento", ["lote_id"], unique=False)

    # ---------------------------------------------------------------- lotes
    with op.batch_alter_table("lotes") as lotes:
        lotes.add_column(sa.Column("codigo_trazabilidad", sa.String(length=40), nullable=True))
        lotes.add_column(sa.Column("variedad", sa.String(length=60), nullable=True))
        lotes.add_column(sa.Column("anada", sa.Integer(), nullable=True))
        lotes.add_column(sa.Column("region", sa.String(length=80), nullable=True))
        lotes.add_column(sa.Column("tipo_vino", sa.String(length=10), nullable=True))
        lotes.add_column(sa.Column("estilo", sa.String(length=60), nullable=True))
        lotes.add_column(sa.Column("parcela_id", sa.Integer(), nullable=True))
        lotes.add_column(sa.Column("destino_propuesto", sa.String(length=20), nullable=True))
        lotes.add_column(sa.Column("estado", sa.String(length=20), nullable=True))
        lotes.create_foreign_key("fk_lotes_parcela_id_parcelas", "parcelas", ["parcela_id"], ["id"])

    _completar_lotes_existentes()

    with op.batch_alter_table("lotes") as lotes:
        lotes.alter_column("codigo_trazabilidad", existing_type=sa.String(length=40), nullable=False)
    op.create_index("ix_lotes_codigo_trazabilidad", "lotes", ["codigo_trazabilidad"], unique=True)

    # -------------------------------------------------------------- análisis
    with op.batch_alter_table("analisis") as analisis:
        for col in VARIABLES_MODELO:
            analisis.alter_column(col, existing_type=sa.Float(), nullable=True)
        analisis.add_column(sa.Column("etapa", sa.String(length=20), nullable=True))
        for col in OTROS_ANALISIS:
            analisis.add_column(sa.Column(col, sa.Float(), nullable=True))

    # ------------------------------------------------------------ decisiones
    op.add_column("decisiones", sa.Column("version_modelo", sa.String(length=40), nullable=True))
    op.execute(
        """
        UPDATE decisiones SET version_modelo = (
            SELECT p.version_modelo FROM predicciones p
            JOIN analisis a ON a.id = p.analisis_id
            WHERE a.lote_id = decisiones.lote_id
            ORDER BY a.id DESC LIMIT 1
        )
        """
    )


def _completar_lotes_existentes() -> None:
    """Código de trazabilidad para cada lote que ya existía, y datos de identidad de la demo."""
    conexion = op.get_bind()
    lotes = sa.table(
        "lotes",
        sa.column("id", sa.Integer), sa.column("es_demo", sa.Boolean),
        sa.column("codigo_trazabilidad", sa.String), sa.column("tipo_vino", sa.String),
        sa.column("region", sa.String),
    )
    contador: dict[str, int] = {}
    for lote_id, es_demo in conexion.execute(sa.select(lotes.c.id, lotes.c.es_demo).order_by(lotes.c.id)):
        prefijo = "BPU-00-XXX-M00-" if es_demo else "SIN-00-XXX-M00-"
        contador[prefijo] = contador.get(prefijo, 0) + 1
        valores = {"codigo_trazabilidad": f"{prefijo}{contador[prefijo]:03d}"}
        if es_demo:
            valores.update(tipo_vino="blanco", region="base pública")
        conexion.execute(lotes.update().where(lotes.c.id == lote_id).values(**valores))


def downgrade() -> None:
    conexion = op.get_bind()
    incompletos = conexion.execute(sa.text(
        "SELECT COUNT(*) FROM analisis WHERE "
        + " OR ".join(f'"{c}" IS NULL' for c in VARIABLES_MODELO)
    )).scalar()
    if incompletos:
        raise RuntimeError(
            f"No se puede regresar a la versión anterior: hay {incompletos} análisis incompletos "
            "(les faltan variables del modelo) y esa versión exige las 11. "
            "Esta migración no borra datos por su cuenta."
        )

    op.drop_column("decisiones", "version_modelo")

    with op.batch_alter_table("analisis") as analisis:
        for col in OTROS_ANALISIS:
            analisis.drop_column(col)
        analisis.drop_column("etapa")
        for col in VARIABLES_MODELO:
            analisis.alter_column(col, existing_type=sa.Float(), nullable=False)

    op.drop_index("ix_lotes_codigo_trazabilidad", table_name="lotes")
    with op.batch_alter_table("lotes") as lotes:
        lotes.drop_constraint("fk_lotes_parcela_id_parcelas", type_="foreignkey")
        for col in ("estado", "destino_propuesto", "parcela_id", "estilo", "tipo_vino", "region",
                    "anada", "variedad", "codigo_trazabilidad"):
            lotes.drop_column(col)

    op.drop_index("ix_almacenamiento_lote_id", table_name="almacenamiento")
    op.drop_table("almacenamiento")
    op.drop_index("ix_catas_lote_id", table_name="catas")
    op.drop_table("catas")
    op.drop_index("ix_eventos_proceso_lote_id", table_name="eventos_proceso")
    op.drop_table("eventos_proceso")
    op.drop_index("ix_campanias_vinedo_parcela_id", table_name="campanias_vinedo")
    op.drop_table("campanias_vinedo")
    op.drop_index("ix_parcelas_codigo", table_name="parcelas")
    op.drop_table("parcelas")
