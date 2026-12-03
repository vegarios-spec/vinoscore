"""Esquema inicial: las 5 tablas que tenía VinoScore antes de ampliar el modelo de datos.

Es una copia fiel de lo que antes creaba `Base.metadata.create_all()`: mismas tablas,
columnas, índices y restricciones. No se le cambia nada, para que una base creada con la
versión anterior y una base creada con esta migración sean idénticas.

Revision ID: 0001_esquema_inicial
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_esquema_inicial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lotes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("codigo", sa.String(length=60), nullable=False),
        sa.Column("tanque", sa.String(length=60), nullable=False),
        sa.Column("fecha", sa.DateTime(), nullable=False),
        sa.Column("es_demo", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lotes_codigo", "lotes", ["codigo"], unique=True)
    op.create_index("ix_lotes_fecha", "lotes", ["fecha"], unique=False)
    op.create_index("ix_lotes_tanque", "lotes", ["tanque"], unique=False)

    op.create_table(
        "analisis",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lote_id", sa.Integer(), nullable=False),
        sa.Column("id_cliente", sa.String(length=64), nullable=True),
        sa.Column("capturado_por", sa.String(length=80), nullable=False),
        sa.Column("fecha", sa.DateTime(), nullable=False),
        sa.Column("fixed_acidity", sa.Float(), nullable=False),
        sa.Column("volatile_acidity", sa.Float(), nullable=False),
        sa.Column("citric_acid", sa.Float(), nullable=False),
        sa.Column("residual_sugar", sa.Float(), nullable=False),
        sa.Column("chlorides", sa.Float(), nullable=False),
        sa.Column("free_sulfur_dioxide", sa.Float(), nullable=False),
        sa.Column("total_sulfur_dioxide", sa.Float(), nullable=False),
        sa.Column("density", sa.Float(), nullable=False),
        sa.Column("pH", sa.Float(), nullable=False),
        sa.Column("sulphates", sa.Float(), nullable=False),
        sa.Column("alcohol", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id_cliente"),
    )
    op.create_index("ix_analisis_lote_id", "analisis", ["lote_id"], unique=False)

    op.create_table(
        "predicciones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("analisis_id", sa.Integer(), nullable=False),
        sa.Column("probabilidad", sa.Float(), nullable=False),
        sa.Column("semaforo", sa.String(length=10), nullable=False),
        sa.Column("umbral_usado", sa.Float(), nullable=False),
        sa.Column("razones", sa.JSON(), nullable=False),
        sa.Column("advertencias", sa.JSON(), nullable=False),
        sa.Column("version_modelo", sa.String(length=40), nullable=False),
        sa.Column("fecha", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("analisis_id"),
        sa.ForeignKeyConstraint(["analisis_id"], ["analisis.id"]),
    )
    op.create_index("ix_predicciones_probabilidad", "predicciones", ["probabilidad"], unique=False)

    op.create_table(
        "decisiones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lote_id", sa.Integer(), nullable=False),
        sa.Column("decision", sa.String(length=30), nullable=False),
        sa.Column("quien", sa.String(length=80), nullable=False),
        sa.Column("fecha", sa.DateTime(), nullable=False),
        sa.Column("comentario", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["lote_id"], ["lotes.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_decisiones_lote_id", "decisiones", ["lote_id"], unique=False)

    op.create_table(
        "configuracion",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("umbral_activo", sa.Float(), nullable=False),
        sa.Column("costo_falso_premium", sa.Float(), nullable=False),
        sa.Column("costo_bueno_perdido", sa.Float(), nullable=False),
        sa.Column("actualizado", sa.DateTime(), nullable=False),
        sa.Column("actualizado_por", sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("configuracion")
    op.drop_index("ix_decisiones_lote_id", table_name="decisiones")
    op.drop_table("decisiones")
    op.drop_index("ix_predicciones_probabilidad", table_name="predicciones")
    op.drop_table("predicciones")
    op.drop_index("ix_analisis_lote_id", table_name="analisis")
    op.drop_table("analisis")
    op.drop_index("ix_lotes_tanque", table_name="lotes")
    op.drop_index("ix_lotes_fecha", table_name="lotes")
    op.drop_index("ix_lotes_codigo", table_name="lotes")
    op.drop_table("lotes")
