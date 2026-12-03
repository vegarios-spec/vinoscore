"""Pruebas de la cata: atributos de 1 a 5, calificación de 0 a 10 y que sirva de dato."""
import pytest
from sqlalchemy.exc import IntegrityError

from api.db import SessionLocal
from api.models import Cata

ATRIBUTOS = ["color", "limpidez", "aroma", "defectos", "acidez", "dulzor", "tanino", "cuerpo", "persistencia"]


def _lote(client, nombre="L-CATA"):
    return client.post("/lotes", json={"codigo": nombre, "variedad": "Malbec", "anada": 2027,
                                       "melga": "M03", "etapa": "crianza"}).json()


def _cata(lote_id, **extra):
    return {"lote_id": lote_id, "catador": "Enóloga", "calificacion_global": 7.5,
            **{a: 4 for a in ATRIBUTOS}, **extra}


def test_cata_completa_se_guarda_y_se_devuelve(client):
    lote = _lote(client)
    r = client.post("/catas", json=_cata(lote["id"], notas="Fruta roja, tanino sedoso", etapa="crianza"))
    assert r.status_code == 201
    cata = r.json()
    assert cata["calificacion_global"] == 7.5
    assert cata["atributos"] == {a: 4 for a in ATRIBUTOS}
    assert cata["codigo_trazabilidad"] == lote["codigo_trazabilidad"]
    assert cata["catador"] == "Enóloga" and cata["etapa"] == "crianza"
    assert client.get(f"/lotes/{lote['id']}/catas").json()[0]["id"] == cata["id"]


def test_son_exactamente_9_atributos(client):
    cuerpo = _cata(_lote(client)["id"])
    assert len([k for k in cuerpo if k in ATRIBUTOS]) == 9
    assert set(client.get("/catalogos").json()["atributos_cata"][i]["clave"] for i in range(9)) == set(ATRIBUTOS)


@pytest.mark.parametrize("atributo", ATRIBUTOS)
@pytest.mark.parametrize("valor", [0, 6, -1, 2.5, "mucho"])
def test_cada_atributo_va_de_1_a_5_enteros(client, atributo, valor):
    lote = _lote(client)
    r = client.post("/catas", json=_cata(lote["id"], **{atributo: valor}))
    assert r.status_code == 422, (atributo, valor)
    assert client.get(f"/lotes/{lote['id']}/catas").json() == []


@pytest.mark.parametrize("extremo", [1, 5])
def test_los_extremos_1_y_5_valen(client, extremo):
    lote = _lote(client)
    r = client.post("/catas", json=_cata(lote["id"], **{a: extremo for a in ATRIBUTOS}))
    assert r.status_code == 201


@pytest.mark.parametrize("global_,codigo", [(0, 201), (10, 201), (6.5, 201), (-0.1, 422), (10.1, 422),
                                            (11, 422), ("x", 422)])
def test_calificacion_global_de_0_a_10(client, global_, codigo):
    lote = _lote(client)
    assert client.post("/catas", json=_cata(lote["id"], calificacion_global=global_)).status_code == codigo


def test_la_calificacion_global_es_obligatoria_pero_los_atributos_no(client):
    lote = _lote(client)
    sin_global = {"lote_id": lote["id"], "color": 3}
    assert client.post("/catas", json=sin_global).status_code == 422
    solo_global = client.post("/catas", json={"lote_id": lote["id"], "calificacion_global": 8})
    assert solo_global.status_code == 201
    assert solo_global.json()["atributos"]["color"] is None  # lo que no se calificó queda vacío, no en 0


def test_la_cata_se_ubica_por_id_nombre_o_codigo_de_trazabilidad(client):
    lote = _lote(client)
    for ref in ({"lote_id": lote["id"]}, {"codigo": "l-cata"}, {"codigo": lote["codigo_trazabilidad"].lower()}):
        cuerpo = {"calificacion_global": 7, **ref}
        assert client.post("/catas", json=cuerpo).status_code == 201, ref
    assert len(client.get(f"/lotes/{lote['id']}/catas").json()) == 3


def test_cata_de_un_lote_que_no_existe_o_sin_lote(client):
    assert client.post("/catas", json={"lote_id": 999, "calificacion_global": 7}).status_code == 404
    assert client.post("/catas", json={"codigo": "NO-EXISTE", "calificacion_global": 7}).status_code == 404
    assert client.post("/catas", json={"calificacion_global": 7}).status_code == 422  # no dice cuál lote
    assert client.post("/catas", json={"codigo": "XYZ-MAL", "calificacion_global": 7}).status_code == 404


def test_la_misma_cata_enviada_dos_veces_no_se_duplica(client):
    lote = _lote(client)
    cuerpo = _cata(lote["id"], id_cliente="cata-uuid-1")
    a = client.post("/catas", json=cuerpo).json()
    b = client.post("/catas", json=cuerpo).json()
    assert a["id"] == b["id"]
    assert len(client.get(f"/lotes/{lote['id']}/catas").json()) == 1


def test_la_base_tambien_impide_valores_fuera_de_rango(client):
    lote = _lote(client)
    with SessionLocal() as db:
        db.add(Cata(lote_id=lote["id"], color=9, calificacion_global=5))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(Cata(lote_id=lote["id"], calificacion_global=11))
        with pytest.raises(IntegrityError):
            db.commit()


def test_la_cata_aparece_en_la_ficha_y_en_el_csv(client):
    lote = _lote(client)
    client.post("/catas", json=_cata(lote["id"], calificacion_global=8, notas="Equilibrado"))
    linea = client.get(f"/lotes/{lote['id']}").json()["linea_tiempo"]
    cata = next(i for i in linea if i["tipo"] == "cata")
    assert cata["titulo"] == "Cata: 8 de 10"
    assert "Equilibrado" in cata["detalle"] and "Aroma 4" in cata["detalle"]
    csv = client.get("/exportar.csv").text.strip().splitlines()
    cabecera = csv[0].lstrip("﻿").split(",")
    assert csv[1].split(",")[cabecera.index("Calificación de la última cata")] == "8.0"
