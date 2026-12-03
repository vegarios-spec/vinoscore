"""Usuarios con rol y reglas por fila (RLS).

- lotes, analisis, decisiones y catas guardan el id del usuario (Supabase Auth) que los creó:
  así la enóloga ve solo sus lotes y se sabe quién decidió.
- Solo en PostgreSQL: se activa la seguridad por fila (RLS) en TODAS las tablas. Esto importa
  porque la clave "anon" de Supabase va dentro de la web: sin RLS, cualquiera podría leer o
  escribir las tablas directo por la API de datos de Supabase, saltándose esta API.
  * Sin políticas, nadie (anon ni authenticated) lee ni escribe por esa vía.
  * Si existe Supabase Auth (funciones auth.jwt() y auth.uid()), se agregan políticas de SOLO
    LECTURA que repiten las reglas de la API (api/auth.py:puede_ver_lote): dirección, consulta y
    administración ven todo; la enóloga solo sus lotes; y cada quien ve solo datos reales o solo
    datos DEMO según su cuenta. Escribir se hace únicamente a través de la API (que usa la
    conexión directa a la base, que no pasa por RLS).
  * No se usa FORCE ROW LEVEL SECURITY a propósito: la API se conecta como dueño de las tablas.
- SQLite (computadora local): solo las columnas nuevas; no tiene RLS.

Revision ID: 0003_usuarios_y_reglas_por_fila
Revises: 0002_modelo_datos_trazabilidad
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_usuarios_y_reglas_por_fila"
down_revision = "0002_modelo_datos_trazabilidad"
branch_labels = None
depends_on = None

TABLAS = (
    "lotes", "analisis", "predicciones", "decisiones", "configuracion", "parcelas",
    "campanias_vinedo", "eventos_proceso", "catas", "almacenamiento", "alembic_version",
)
POLITICA = "vinoscore_lectura"

_ROL = "(auth.jwt() -> 'app_metadata' ->> 'rol')"
_DEMO = "COALESCE(CAST(auth.jwt() -> 'app_metadata' ->> 'demo' AS boolean), false)"
_TODOS = f"{_ROL} IN ('enologa', 'direccion', 'consulta', 'admin')"
_DE_LOTE = "EXISTS (SELECT 1 FROM public.lotes l WHERE l.id = {tabla}.lote_id)"

# tabla -> condición de la política de lectura
CONDICIONES = {
    "lotes": (
        f"es_demo = {_DEMO} AND ({_ROL} IN ('direccion', 'consulta', 'admin') "
        f"OR ({_ROL} = 'enologa' AND ({_DEMO} OR usuario_id = CAST(auth.uid() AS text))))"
    ),
    "analisis": _DE_LOTE.format(tabla="analisis"),
    "predicciones": "EXISTS (SELECT 1 FROM public.analisis a WHERE a.id = predicciones.analisis_id)",
    "decisiones": _DE_LOTE.format(tabla="decisiones"),
    "eventos_proceso": _DE_LOTE.format(tabla="eventos_proceso"),
    "catas": _DE_LOTE.format(tabla="catas"),
    "almacenamiento": _DE_LOTE.format(tabla="almacenamiento"),
    # Los datos del viñedo son reales: no se muestran en el modo demostración.
    "parcelas": f"{_TODOS} AND NOT {_DEMO}",
    "campanias_vinedo": f"{_TODOS} AND NOT {_DEMO}",
    # La regla de decisión: fila 1 para datos reales, fila 2 para el modo demostración.
    "configuracion": f"{_TODOS} AND id = CASE WHEN {_DEMO} THEN 2 ELSE 1 END",
}


def sentencias_rls() -> list[str]:
    """El SQL de RLS para PostgreSQL (separado para poder revisarlo sin conectarse)."""
    sql = [f'ALTER TABLE public."{t}" ENABLE ROW LEVEL SECURITY' for t in TABLAS]
    politicas = [
        f'DROP POLICY IF EXISTS {POLITICA} ON public."{t}"; '
        f'CREATE POLICY {POLITICA} ON public."{t}" FOR SELECT TO authenticated USING ({c});'
        for t, c in CONDICIONES.items()
    ]
    revocar = [
        f'REVOKE ALL ON public."{t}" FROM anon; '
        f'REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON public."{t}" FROM authenticated;'
        for t in TABLAS
    ]
    # Las políticas y los permisos solo existen donde hay Supabase Auth.
    sql.append(
        "DO $vs$ BEGIN "
        "IF to_regprocedure('auth.jwt()') IS NULL OR to_regprocedure('auth.uid()') IS NULL "
        "OR NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') "
        "OR NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN "
        "RAISE NOTICE 'Sin Supabase Auth: RLS activado sin politicas.'; RETURN; END IF; "
        + " ".join(politicas) + " " + " ".join(revocar) + " END $vs$"
    )
    return sql


def upgrade() -> None:
    with op.batch_alter_table("lotes") as t:
        t.add_column(sa.Column("usuario_id", sa.String(length=36), nullable=True))
        t.create_index("ix_lotes_usuario_id", ["usuario_id"], unique=False)
    for nombre in ("analisis", "decisiones", "catas"):
        with op.batch_alter_table(nombre) as t:
            t.add_column(sa.Column("usuario_id", sa.String(length=36), nullable=True))

    if op.get_bind().dialect.name == "postgresql":
        for s in sentencias_rls():
            op.execute(s)


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DO $vs$ BEGIN "
            "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN "
            + " ".join(f'DROP POLICY IF EXISTS {POLITICA} ON public."{t}";' for t in CONDICIONES)
            + " END IF; END $vs$"
        )
        for t in TABLAS:
            op.execute(f'ALTER TABLE public."{t}" DISABLE ROW LEVEL SECURITY')

    for nombre in ("catas", "decisiones", "analisis"):
        with op.batch_alter_table(nombre) as t:
            t.drop_column("usuario_id")
    with op.batch_alter_table("lotes") as t:
        t.drop_index("ix_lotes_usuario_id")
        t.drop_column("usuario_id")
