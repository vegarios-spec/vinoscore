"""Un análisis al que le faltan variables del modelo se guarda igual, sin inventar valores."""
import pytest
from sqlalchemy import select

from api import servicio_modelo as sm
from api.db import SessionLocal
from api.models import Analisis, Prediccion
from api.tests.conftest import VARIABLES_FALTANTES, VINO_NORMAL


def test_se_guarda_y_dice_que_no_hay_evaluacion(client, captura_incompleta):
    r = client.post("/analisis", json=captura_incompleta())
    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["evaluado"] is False
    assert cuerpo["probabilidad"] is None and cuerpo["semaforo"] is None and cuerpo["etiqueta"] is None
    assert cuerpo["razones"] == []
    assert cuerpo["mensaje_evaluacion"] == "Sin evaluación: faltan 3 variables del modelo"
    assert sorted(cuerpo["faltantes"]) == sorted(VARIABLES_FALTANTES)
    assert set(cuerpo["faltantes_nombres"]) == {"Densidad", "Alcohol", "pH"}


def test_no_se_inventa_ningun_valor_ni_prediccion(client, captura_incompleta):
    analisis_id = client.post("/analisis", json=captura_incompleta()).json()["analisis_id"]
    with SessionLocal() as db:
        a = db.get(Analisis, analisis_id)
        for clave in VARIABLES_FALTANTES:
            assert getattr(a, clave) is None, clave        # ni 0, ni la mediana, ni el promedio
        assert a.chlorides == VINO_NORMAL["chlorides"]     # lo que sí se midió, intacto
        assert db.scalars(select(Prediccion)).all() == []  # y no hay predicción
        assert set(a.faltantes()) == set(VARIABLES_FALTANTES)


@pytest.mark.parametrize("quitar, esperado", [
    (1, "Sin evaluación: falta 1 variable del modelo"),
    (2, "Sin evaluación: faltan 2 variables del modelo"),
    (10, "Sin evaluación: faltan 10 variables del modelo"),
])
def test_el_mensaje_cuenta_las_variables_que_faltan(client, captura, quitar, esperado):
    # Se capturan solo las primeras (11 - quitar) variables.
    vino = dict(list(VINO_NORMAL.items())[: 11 - quitar])
    r = client.post("/analisis", json={"codigo": f"L-{quitar}", **vino})
    assert r.status_code == 201
    assert r.json()["mensaje_evaluacion"] == esperado


def test_con_las_11_variables_si_se_evalua(client, captura):
    r = client.post("/analisis", json=captura()).json()
    assert r["evaluado"] is True and r["mensaje_evaluacion"] is None and r["faltantes"] == []
    assert r["probabilidad"] is not None and len(r["razones"]) == 3


def test_el_modelo_no_cambia_sigue_pidiendo_las_11():
    incompleto = {k: v for k, v in VINO_NORMAL.items() if k != "alcohol"}
    with pytest.raises(ValueError, match="alcohol"):
        sm.predecir(incompleto)
    assert len(sm.ORDEN_MODELO) == 11


def test_hace_falta_al_menos_un_analisis(client):
    assert client.post("/analisis", json={"codigo": "L-VACIO"}).status_code == 422
    assert client.get("/lotes").json() == []


def test_solo_otros_analisis_tambien_se_guarda(client):
    r = client.post("/analisis", json={"codigo": "L-MAL", "acido_malico": 1.8, "acido_lactico": 0.2,
                                       "etapa": "malolactica"})
    assert r.status_code == 201
    assert r.json()["mensaje_evaluacion"] == "Sin evaluación: faltan 11 variables del modelo"
    ficha = client.get(f"/lotes/{r.json()['lote_id']}").json()
    assert ficha["otros"] == {"acido_malico": 1.8, "acido_lactico": 0.2}
    assert ficha["valores"] == {}


def test_los_otros_analisis_se_guardan_junto_a_los_11(client, captura):
    extra = {"acidez_total": 5.6, "glucosa_fructosa": 1.2, "acido_malico": 0.4, "acido_lactico": 1.1,
             "glicerol": 8.5, "temperatura_muestra": 18.5}
    r = client.post("/analisis", json=captura("L-OTROS", **extra, etapa="malolactica")).json()
    assert r["evaluado"] is True
    ficha = client.get(f"/lotes/{r['lote_id']}").json()
    assert ficha["otros"] == extra
    with SessionLocal() as db:
        assert db.get(Analisis, r["analisis_id"]).etapa == "malolactica"


def test_los_otros_analisis_no_cambian_la_probabilidad(client, captura):
    a = client.post("/analisis", json=captura("A")).json()
    b = client.post("/analisis", json=captura("B", acidez_total=9.9, glicerol=20, acido_malico=5)).json()
    assert a["probabilidad"] == pytest.approx(b["probabilidad"])  # el modelo usa solo las 11


@pytest.mark.parametrize("campo, valor", [
    ("acidez_total", -1), ("acidez_total", 51), ("glucosa_fructosa", 501), ("acido_malico", 21),
    ("acido_lactico", -0.1), ("glicerol", 51), ("temperatura_muestra", 61), ("temperatura_muestra", -11),
])
def test_los_otros_analisis_tienen_limites_de_captura(client, captura_incompleta, campo, valor):
    assert client.post("/analisis", json=captura_incompleta(**{campo: valor})).status_code == 422


def test_los_avisos_de_rango_siguen_para_lo_que_si_se_capturo(client, captura_incompleta):
    r = client.post("/analisis", json=captura_incompleta(chlorides=0.25)).json()
    assert r["evaluado"] is False
    assert any("Cloruros" in a for a in r["advertencias"])


def test_el_lote_sin_evaluacion_aparece_en_la_lista_al_final(client, captura, captura_incompleta):
    client.post("/analisis", json=captura_incompleta("L-SIN"))
    client.post("/analisis", json=captura("L-CON"))
    lotes = client.get("/lotes").json()
    assert [l["codigo"] for l in lotes] == ["L-CON", "L-SIN"]
    sin = lotes[1]
    assert sin["probabilidad"] is None and sin["semaforo"] is None
    assert sin["mensaje_evaluacion"] == "Sin evaluación: faltan 3 variables del modelo"
    assert lotes[0]["mensaje_evaluacion"] is None
    # Filtrar por color nunca trae los lotes sin evaluación.
    for color in ("verde", "amarillo", "rojo"):
        assert all(l["codigo"] != "L-SIN" for l in client.get("/lotes", params={"semaforo": color}).json())


def test_la_ficha_de_un_lote_sin_evaluacion_se_puede_abrir(client, captura_incompleta):
    lote_id = client.post("/analisis", json=captura_incompleta()).json()["lote_id"]
    ficha = client.get(f"/lotes/{lote_id}").json()
    assert ficha["probabilidad"] is None and ficha["razones"] == []
    assert ficha["mensaje_evaluacion"] == "Sin evaluación: faltan 3 variables del modelo"
    assert set(ficha["faltantes"]) == set(VARIABLES_FALTANTES)
    assert "chlorides" in ficha["valores"] and "pH" not in ficha["valores"]


def test_un_analisis_completo_posterior_evalua_el_lote(client, captura, captura_incompleta):
    primero = client.post("/analisis", json=captura_incompleta("L-SEG")).json()
    assert primero["evaluado"] is False
    segundo = client.post("/analisis", json=captura("L-SEG")).json()
    assert segundo["evaluado"] is True and segundo["lote_id"] == primero["lote_id"]
    assert client.get(f"/lotes/{primero['lote_id']}").json()["mensaje_evaluacion"] is None


def test_un_analisis_incompleto_posterior_no_borra_la_evaluacion_anterior(client, captura, captura_incompleta):
    completo = client.post("/analisis", json=captura("L-SEG")).json()
    client.post("/analisis", json=captura_incompleta("L-SEG"))
    ficha = client.get(f"/lotes/{completo['lote_id']}").json()
    assert ficha["probabilidad"] == pytest.approx(completo["probabilidad"])
    assert ficha["analisis_id"] == completo["analisis_id"]
    analisis = [i for i in ficha["linea_tiempo"] if i["tipo"] == "analisis"]
    assert len(analisis) == 2  # los dos están en la historia
    assert "Sin evaluación: faltan 3 variables del modelo" in analisis[1]["detalle"]
    assert analisis[1]["semaforo"] is None and analisis[0]["semaforo"] is not None


def test_no_se_puede_simular_un_lote_sin_analisis_completo(client, captura_incompleta):
    lote_id = client.post("/analisis", json=captura_incompleta()).json()["lote_id"]
    assert client.post("/simular", json={"lote_id": lote_id, "valores": {"alcohol": 12}}).status_code == 422


def test_el_mismo_envio_incompleto_no_se_duplica(client, captura_incompleta):
    cuerpo = captura_incompleta(id_cliente="inc-1")
    a = client.post("/analisis", json=cuerpo).json()
    b = client.post("/analisis", json=cuerpo).json()
    assert a["analisis_id"] == b["analisis_id"] and b["evaluado"] is False
