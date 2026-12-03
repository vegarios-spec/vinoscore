"""Pruebas de las migraciones de Alembic: esquema anterior, datos que se conservan y arranque."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from api import migraciones, models  # noqa: F401
from api.db import Base
from api.migraciones import REVISION_INICIAL, preparar_base

REV_0002 = "0002_modelo_datos_trazabilidad"
HEAD = "0003_usuarios_y_reglas_por_fila"
ESQUEMA_ANTERIOR = Path(__file__).with_name("esquema_anterior.sql")


@pytest.fixture()
def motor(tmp_path):
    e = create_engine(f"sqlite:///{(tmp_path / 'm.db').as_posix()}")
    yield e
    e.dispose()


def _subir(motor, destino: str) -> None:
    with motor.begin() as conexion:
        command.upgrade(migraciones._configuracion(conexion), destino)


def _bajar(motor, destino: str) -> None:
    with motor.begin() as conexion:
        command.downgrade(migraciones._configuracion(conexion), destino)


def _ddl(motor) -> list[str]:
    with motor.connect() as c:
        filas = c.execute(text(
            "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL AND name != 'alembic_version' "
            "ORDER BY type DESC, name")).all()
    return [re.sub(r"\s+", " ", f[0]).strip() for f in filas]


def _base_anterior(motor) -> None:
    """Una base como la del prototipo: esquema 0001 con lotes DEMO, un lote propio, análisis,
    predicción y decisiones."""
    _subir(motor, REVISION_INICIAL)
    with motor.begin() as c:
        c.execute(text("""
            INSERT INTO lotes (id, codigo, tanque, fecha, es_demo) VALUES
              (1, 'DEMO-01', 'T-01', '2026-11-20 10:00:00', 1),
              (2, 'DEMO-02', 'T-02', '2026-11-21 10:00:00', 1),
              (3, 'L-PROPIO', 'T-03', '2026-11-22 10:00:00', 0)
        """))
        c.execute(text("""
            INSERT INTO analisis (id, lote_id, id_cliente, capturado_por, fecha, fixed_acidity,
              volatile_acidity, citric_acid, residual_sugar, chlorides, free_sulfur_dioxide,
              total_sulfur_dioxide, density, "pH", sulphates, alcohol) VALUES
              (1, 1, 'abc', 'Enóloga', '2026-11-20 10:00:00', 6.7, .26, .32, 3.5, .036, 33, 120, .9916, 3.23, .48, 11.6),
              (2, 3, NULL, 'Enóloga', '2026-11-22 10:00:00', 7.1, .30, .30, 4.0, .040, 30, 110, .9920, 3.20, .50, 11.0)
        """))
        c.execute(text("""
            INSERT INTO predicciones (id, analisis_id, probabilidad, semaforo, umbral_usado, razones,
              advertencias, version_modelo, fecha) VALUES
              (1, 1, .7, 'verde', .5, '[]', '[]', 'rf-1', '2026-11-20 10:00:00')
        """))
        c.execute(text("""
            INSERT INTO decisiones (id, lote_id, decision, quien, fecha, comentario) VALUES
              (1, 1, 'Premium', 'Sergio', '2026-11-21 10:00:00', 'bien'),
              (2, 3, 'Estándar', 'Sergio', '2026-11-23 10:00:00', 'sin evaluar')
        """))


def test_0001_crea_el_esquema_anterior_tal_cual(motor):
    """La primera migración reproduce, línea por línea, lo que antes creaba create_all()."""
    _subir(motor, REVISION_INICIAL)
    esperado = [re.sub(r"\s+", " ", b).strip().rstrip(";").strip()
                for b in ESQUEMA_ANTERIOR.read_text(encoding="utf-8").split(";\n") if b.strip()]
    assert _ddl(motor) == esperado


def test_0002_conserva_los_datos_y_completa_la_identidad(motor):
    _base_anterior(motor)
    _subir(motor, HEAD)
    con = sqlite3.connect(motor.url.database)
    con.row_factory = sqlite3.Row
    lotes = {r["codigo"]: r for r in con.execute("SELECT * FROM lotes")}
    # DEMO: blanco, añada desconocida, región base pública, con su código de trazabilidad.
    for nombre, codigo in (("DEMO-01", "BPU-00-XXX-M00-001"), ("DEMO-02", "BPU-00-XXX-M00-002")):
        assert lotes[nombre]["codigo_trazabilidad"] == codigo
        assert lotes[nombre]["tipo_vino"] == "blanco"
        assert lotes[nombre]["anada"] is None
        assert lotes[nombre]["region"] == "base pública"
    # Un lote que no es de demostración no se inventa un tipo de vino ni una región.
    assert lotes["L-PROPIO"]["codigo_trazabilidad"] == "SIN-00-XXX-M00-001"
    assert lotes["L-PROPIO"]["tipo_vino"] is None and lotes["L-PROPIO"]["region"] is None
    # Los datos de antes siguen igual.
    assert con.execute("SELECT COUNT(*) FROM analisis").fetchone()[0] == 2
    a = con.execute("SELECT * FROM analisis WHERE id = 1").fetchone()
    assert (a["pH"], a["alcohol"], a["id_cliente"], a["lote_id"]) == (3.23, 11.6, "abc", 1)
    assert con.execute("SELECT probabilidad, version_modelo FROM predicciones").fetchall()[0][:] == (0.7, "rf-1")
    # Cada decisión recibe la versión del modelo del lote (o nada si el lote no estaba evaluado).
    versiones = dict(con.execute("SELECT id, version_modelo FROM decisiones").fetchall())
    assert versiones == {1: "rf-1", 2: None}


def test_el_esquema_final_coincide_con_los_modelos(motor):
    """Sin diferencias entre lo que dejan las migraciones y lo que declaran los modelos."""
    _subir(motor, "head")
    with motor.connect() as c:
        contexto = MigrationContext.configure(c, opts={"compare_type": True})
        assert compare_metadata(contexto, Base.metadata) == []


def test_los_9_atributos_y_tablas_nuevas_existen(motor):
    _subir(motor, "head")
    insp = inspect(motor)
    assert {"parcelas", "campanias_vinedo", "eventos_proceso", "catas", "almacenamiento"} <= set(
        insp.get_table_names())
    cols = {c["name"] for c in insp.get_columns("analisis")}
    assert {"acidez_total", "glucosa_fructosa", "acido_malico", "acido_lactico", "glicerol",
            "temperatura_muestra", "etapa"} <= cols
    assert "version_modelo" in {c["name"] for c in insp.get_columns("decisiones")}


def test_tras_migrar_id_cliente_sigue_siendo_unico_y_el_analisis_puede_ser_incompleto(motor):
    _base_anterior(motor)
    _subir(motor, HEAD)
    with pytest.raises(IntegrityError):
        with motor.begin() as c:
            c.execute(text("INSERT INTO analisis (lote_id, id_cliente, capturado_por, fecha) "
                           "VALUES (1, 'abc', 'E', '2026-12-01 10:00:00')"))
    with motor.begin() as c:  # un análisis con una sola variable ya es válido
        c.execute(text('INSERT INTO analisis (lote_id, capturado_por, fecha, "pH") '
                       "VALUES (1, 'E', '2026-12-01 10:00:00', 3.2)"))
    with pytest.raises(IntegrityError):  # el código de trazabilidad no se repite
        with motor.begin() as c:
            c.execute(text("INSERT INTO lotes (codigo, tanque, fecha, es_demo, codigo_trazabilidad) "
                           "VALUES ('OTRO', '', '2026-12-01 10:00:00', 0, 'BPU-00-XXX-M00-001')"))


# ------------------------------------------------------------------- arranque
def test_arranque_reconoce_una_base_anterior_sin_alembic(motor):
    """La base del prototipo (creada antes de Alembic) se actualiza sin perder lotes."""
    _base_anterior(motor)
    with motor.begin() as c:
        c.execute(text("DROP TABLE alembic_version"))
    preparar_base(motor)
    with motor.connect() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar() == HEAD
        assert c.execute(text("SELECT COUNT(*) FROM lotes")).scalar() == 3
        assert c.execute(text("SELECT codigo_trazabilidad FROM lotes WHERE codigo='DEMO-01'")).scalar() \
            == "BPU-00-XXX-M00-001"


def test_arranque_reconoce_una_base_creada_con_el_esquema_actual(motor):
    """Una base que ya tiene todo (create_all del esquema nuevo) se marca al día, no se migra."""
    Base.metadata.create_all(motor)
    preparar_base(motor)
    with motor.connect() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar() == HEAD


def test_arranque_en_base_vacia_y_repetido(motor):
    preparar_base(motor)
    preparar_base(motor)  # correrlo otra vez no cambia nada
    with motor.connect() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar() == HEAD
    assert "catas" in inspect(motor).get_table_names()


# ----------------------------------------------------------------- bajar versión
def test_bajar_a_0001_y_volver_a_subir_conserva_los_datos(motor):
    _base_anterior(motor)
    _subir(motor, HEAD)
    _bajar(motor, REVISION_INICIAL)
    insp = inspect(motor)
    assert "catas" not in insp.get_table_names()
    assert "codigo_trazabilidad" not in {c["name"] for c in insp.get_columns("lotes")}
    with motor.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM analisis")).scalar() == 2
    _subir(motor, HEAD)
    with motor.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM lotes")).scalar() == 3


def test_bajar_se_niega_si_hay_analisis_incompletos(motor):
    """Esa versión exige las 11 variables: no se borran datos para lograrlo."""
    _base_anterior(motor)
    _subir(motor, HEAD)
    with motor.begin() as c:
        c.execute(text('INSERT INTO analisis (lote_id, capturado_por, fecha, "pH") '
                       "VALUES (1, 'E', '2026-12-01 10:00:00', 3.2)"))
    with pytest.raises(RuntimeError, match="1 análisis incompletos"):
        _bajar(motor, REVISION_INICIAL)
    with motor.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM analisis")).scalar() == 3


# ------------------------------------------------------------- 0003: usuarios y RLS
def test_0003_agrega_usuario_id_sin_perder_datos(motor):
    _base_anterior(motor)
    _subir(motor, REV_0002)
    _subir(motor, HEAD)
    insp = inspect(motor)
    for tabla in ("lotes", "analisis", "decisiones", "catas"):
        assert "usuario_id" in {c["name"] for c in insp.get_columns(tabla)}, tabla
    with motor.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM lotes")).scalar() == 3
        assert c.execute(text("SELECT COUNT(*) FROM lotes WHERE usuario_id IS NULL")).scalar() == 3


def test_0003_se_puede_bajar_a_0002_y_volver_a_subir(motor):
    _base_anterior(motor)
    _subir(motor, HEAD)
    _bajar(motor, REV_0002)
    insp = inspect(motor)
    for tabla in ("lotes", "analisis", "decisiones", "catas"):
        assert "usuario_id" not in {c["name"] for c in insp.get_columns(tabla)}, tabla
    _subir(motor, HEAD)
    with motor.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM lotes")).scalar() == 3


def test_0003_rls_cubre_todas_las_tablas_de_la_aplicacion():
    """El SQL de RLS (solo PostgreSQL) debe activarse en TODAS las tablas, o quedaría una abierta
    a la clave pública de Supabase."""
    import importlib.util
    ruta = Path(migraciones.__file__).resolve().parent.parent / "alembic" / "versions" / "0003_usuarios_y_reglas_por_fila.py"
    spec = importlib.util.spec_from_file_location("m0003", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sql = " ".join(m.sentencias_rls())
    tablas = set(models.Base.metadata.tables) | {"alembic_version"}
    assert set(m.TABLAS) == tablas
    for t in tablas:
        assert f'ALTER TABLE public."{t}" ENABLE ROW LEVEL SECURITY' in sql, t
        assert f'REVOKE ALL ON public."{t}" FROM anon' in sql, t
    # Solo lectura para usuarios con sesión; nunca políticas de escritura.
    assert "FOR SELECT TO authenticated" in sql
    assert "FOR INSERT" not in sql and "FOR UPDATE" not in sql and "FOR ALL" not in sql
    assert set(m.CONDICIONES) <= set(m.TABLAS)
