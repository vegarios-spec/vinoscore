"""Pruebas del código de trazabilidad: formato, que no se repita, validación y configuración."""
import re

import pytest
from sqlalchemy.exc import IntegrityError

from api import config, servicio_lotes as sl, trazabilidad as traz
from api.catalogos import abreviatura_variedad, tipo_de_variedad
from api.db import SessionLocal
from api.models import Lote
from api.tests.conftest import VINO_NORMAL

FORMATO = re.compile(r"^[A-Z]{3}-\d{2}-[A-Z]{3}-[A-Z0-9]{3}-\d{3}$")


def _lote(client, **datos):
    r = client.post("/lotes", json={"variedad": "Malbec", "anada": 2027, "melga": "M03", **datos})
    assert r.status_code == 201, r.text
    return r.json()


# ------------------------------------------------------------------- formato
def test_el_ejemplo_de_sergio_se_genera_tal_cual(client):
    lote = _lote(client)
    assert lote["codigo_trazabilidad"] == "TUL-27-MAL-M03-001"
    assert FORMATO.match(lote["codigo_trazabilidad"])
    assert lote["region"] == "Valle del Tulum"
    assert lote["tipo_vino"] == "tinto"  # se deduce de la variedad conocida


def test_se_genera_solo_al_crear_el_lote_desde_una_captura(client, captura):
    r = client.post("/analisis", json=captura("L-NUEVO", variedad="Syrah", anada=2027, melga="M01",
                                              etapa="fermentacion"))
    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["codigo_trazabilidad"] == "TUL-27-SYR-M01-001"
    ficha = client.get(f"/lotes/{cuerpo['lote_id']}").json()
    assert ficha["codigo_trazabilidad"] == "TUL-27-SYR-M01-001"
    assert ficha["estado"] == "fermentacion"


def test_un_lote_sin_datos_de_identidad_usa_marcadores_y_no_inventa(client):
    lote = client.post("/lotes", json={}).json()
    assert lote["codigo_trazabilidad"] == "TUL-00-XXX-M00-001"
    assert lote["variedad"] is None and lote["tipo_vino"] is None and lote["anada"] is None
    assert lote["codigo"] == lote["codigo_trazabilidad"]  # sin nombre, el nombre es el código


def test_el_consecutivo_sube_solo_dentro_de_la_misma_combinacion(client):
    assert _lote(client)["codigo_trazabilidad"] == "TUL-27-MAL-M03-001"
    assert _lote(client)["codigo_trazabilidad"] == "TUL-27-MAL-M03-002"
    assert _lote(client, melga="M04")["codigo_trazabilidad"] == "TUL-27-MAL-M04-001"
    assert _lote(client, anada=2028)["codigo_trazabilidad"] == "TUL-28-MAL-M03-001"
    assert _lote(client, variedad="Syrah")["codigo_trazabilidad"] == "TUL-27-SYR-M03-001"


def test_no_se_repite_ni_en_muchas_altas(client):
    codigos = [_lote(client)["codigo_trazabilidad"] for _ in range(25)]
    assert len(set(codigos)) == 25
    assert codigos[-1] == "TUL-27-MAL-M03-025"
    assert all(FORMATO.match(c) for c in codigos)


def test_la_base_impide_repetirlo(client):
    _lote(client)
    with SessionLocal() as db:
        db.add(Lote(codigo="OTRO", codigo_trazabilidad="TUL-27-MAL-M03-001", tanque=""))
        with pytest.raises(IntegrityError):
            db.commit()


def test_si_dos_capturas_chocan_se_reintenta_con_el_siguiente(client, monkeypatch):
    """Simula la carrera: el primer intento pide un consecutivo que otra captura ya ocupó."""
    _lote(client)  # ocupa -001
    original = traz.siguiente_codigo
    intentos = []

    def con_choque(db, **kw):
        intentos.append(1)
        if len(intentos) == 1:  # el primero llega "viejo" y choca con el -001
            return traz.formatear(traz.construir_prefijo(anada=2027, variedad="Malbec", melga="M03"), 1)
        return original(db, **kw)

    monkeypatch.setattr(traz, "siguiente_codigo", con_choque)
    segundo = _lote(client)
    assert len(intentos) == 2
    assert segundo["codigo_trazabilidad"] == "TUL-27-MAL-M03-002"


def test_dos_lotes_con_el_mismo_nombre_no_se_permiten(client):
    assert client.post("/lotes", json={"codigo": "L-1"}).status_code == 201
    assert client.post("/lotes", json={"codigo": "l-1"}).status_code == 409


# ---------------------------------------------------------------- validación
def test_la_api_valida_el_formato_de_un_codigo_escrito_a_mano(client):
    r = client.get("/lotes/trazabilidad/ABC")
    assert r.status_code == 422
    assert "TUL-27-MAL-M03-001" in r.json()["detail"]  # el mensaje trae un ejemplo
    for malo in ("TUL-27-MAL-M03", "TUL-2027-MAL-M03-001", "TUL_27_MAL_M03_001", "tul 27 mal m03 001"):
        assert client.get(f"/lotes/trazabilidad/{malo}").status_code == 422, malo


def test_un_codigo_bien_escrito_que_no_existe_da_404(client):
    assert client.get("/lotes/trazabilidad/TUL-27-MAL-M03-999").status_code == 404


def test_se_encuentra_aunque_se_escriba_en_minusculas(client):
    lote = _lote(client)
    r = client.get("/lotes/trazabilidad/tul-27-mal-m03-001")
    assert r.status_code == 200 and r.json()["id"] == lote["id"]


def test_captura_por_codigo_de_trazabilidad_suma_al_mismo_lote(client, captura):
    lote = _lote(client, codigo="L-QR")
    cuerpo = captura(codigo=None, codigo_trazabilidad="tul-27-mal-m03-001")
    r = client.post("/analisis", json=cuerpo)
    assert r.status_code == 201 and r.json()["lote_id"] == lote["id"]
    assert len(client.get("/lotes").json()) == 1


def test_captura_con_codigo_mal_formado_o_inexistente_o_que_no_coincide(client, captura):
    lote = _lote(client, codigo="L-QR")
    malo = client.post("/analisis", json=captura(codigo=None, codigo_trazabilidad="XYZ"))
    assert malo.status_code == 422
    assert client.post("/analisis", json=captura(
        codigo=None, codigo_trazabilidad="TUL-27-MAL-M03-777")).status_code == 404
    # El nombre y el código tienen que ser del mismo lote.
    otro = client.post("/lotes", json={"codigo": "L-OTRO"}).json()
    r = client.post("/analisis", json=captura("L-OTRO", codigo_trazabilidad=lote["codigo_trazabilidad"]))
    assert r.status_code == 422
    assert otro["id"] != lote["id"]
    assert len(client.get("/lotes").json()) == 2  # nada se guardó de más


def test_el_codigo_no_se_puede_cambiar(client):
    lote = _lote(client)
    r = client.patch(f"/lotes/{lote['id']}", json={"codigo_trazabilidad": "TUL-99-XXX-M99-001"})
    assert r.status_code == 422
    assert client.get(f"/lotes/{lote['id']}").json()["codigo_trazabilidad"] == "TUL-27-MAL-M03-001"


def test_aparece_en_el_resumen_la_ficha_y_el_csv(client, captura):
    nuevo = client.post("/analisis", json=captura("L-CSV", variedad="Malbec", anada=2027, melga="M03")).json()
    assert client.get("/lotes").json()[0]["codigo_trazabilidad"] == nuevo["codigo_trazabilidad"]
    assert client.get(f"/lotes/{nuevo['lote_id']}").json()["codigo_trazabilidad"] == nuevo["codigo_trazabilidad"]
    lineas = client.get("/exportar.csv").text.strip().splitlines()
    assert "Código de trazabilidad" in lineas[0]
    assert "TUL-27-MAL-M03-001" in lineas[1]


def test_la_melga_se_enlaza_con_su_parcela_si_existe(client):
    client.post("/parcelas", json={"codigo": "m3", "variedad": "Malbec", "hectareas": 1.2})
    lote = client.post("/lotes", json={"anada": 2027, "melga": "Melga 3"}).json()
    assert lote["melga"] == "M03"
    assert lote["variedad"] == "Malbec"  # sin variedad dada, hereda la de la parcela
    assert lote["codigo_trazabilidad"] == "TUL-27-MAL-M03-001"


# ----------------------------------------------------------------- las partes
@pytest.mark.parametrize("entrada, esperado", [
    ("M03", "M03"), ("m3", "M03"), ("Melga 3", "M03"), ("3", "M03"), ("M12", "M12"),
    ("Norte", "NORTE"), ("", "M00"), (None, "M00"), ("  ", "M00"), ("###", "M00"),
])
def test_parte_melga(entrada, esperado):
    assert traz.parte_melga(entrada) == esperado


def test_partes_anada_y_variedad():
    assert traz.parte_anada(2027) == "27" and traz.parte_anada(None) == "00"
    assert abreviatura_variedad("Malbec") == "MAL"
    assert abreviatura_variedad("  cabernet franc ") == "CAF"
    assert abreviatura_variedad("Torrontes") == "TOR"  # sin acento también
    assert abreviatura_variedad("Pinot Gris") == "PIN"  # desconocida: sus primeras 3 letras
    assert abreviatura_variedad(None) == "XXX" and abreviatura_variedad("") == "XXX"
    assert tipo_de_variedad("Malbec") == "tinto" and tipo_de_variedad("Chardonnay") == "blanco"
    assert tipo_de_variedad("Pinot Gris") is None  # no se adivina


# ------------------------------------------------------------- configurable
def test_el_formato_es_configurable(client, monkeypatch):
    monkeypatch.setattr(config, "TRAZ_FORMATO", "{variedad}{anada}-{melga}-{n}")
    monkeypatch.setattr(config, "TRAZ_ANCHO_N", 2)
    lote = _lote(client)
    assert lote["codigo_trazabilidad"] == "MAL27-M03-01"
    assert client.get("/lotes/trazabilidad/mal27-m03-01").status_code == 200
    assert client.get("/lotes/trazabilidad/TUL-27-MAL-M03-001").status_code == 422  # ya no es el formato
    assert client.get("/catalogos").json()["trazabilidad"]["ejemplo"] == "MAL27-M03-01"


def test_el_codigo_de_valle_y_la_region_son_configurables(client, monkeypatch):
    monkeypatch.setattr(config, "TRAZ_VALLE", "UCO")
    monkeypatch.setattr(config, "TRAZ_REGION", "Valle de Uco")
    lote = _lote(client)
    assert lote["codigo_trazabilidad"] == "UCO-27-MAL-M03-001" and lote["region"] == "Valle de Uco"


def test_abreviaturas_de_variedad_configurables(client, monkeypatch):
    monkeypatch.setattr(config, "TRAZ_VARIEDADES", '{"Malbec": "MLB", "Bonarda": "BNR"}')
    assert _lote(client)["codigo_trazabilidad"] == "TUL-27-MLB-M03-001"
    assert _lote(client, variedad="Bonarda")["codigo_trazabilidad"] == "TUL-27-BNR-M03-001"


@pytest.mark.parametrize("formato", [
    "{valle}-{anada}",                       # sin consecutivo
    "{valle}-{n}-{anada}",                   # el consecutivo no va al final
    "{valle}{n}",                            # sin separador antes del consecutivo
    "{valle}-{valle}-{n}",                   # parte repetida
    "{valle}-{lote}-{n}",                    # parte que no existe
    "{valle} {n}",                           # separador raro
    "",                                      # vacío
])
def test_un_formato_mal_escrito_se_rechaza(formato):
    with pytest.raises(traz.FormatoInvalido):
        traz.analizar_formato(formato)


def test_buscar_lote_nombre_o_codigo(client):
    lote = _lote(client, codigo="L-9")
    with SessionLocal() as db:
        assert sl.buscar_lote(db, codigo="l-9").id == lote["id"]
        assert sl.buscar_lote(db, codigo="tul-27-mal-m03-001").id == lote["id"]  # un código en el campo "nombre"
        assert sl.buscar_lote(db, codigo="NO-EXISTE") is None
        assert sl.buscar_lote(db) is None


def test_vino_normal_sigue_evaluandose_y_genera_codigo(client, captura):
    r = client.post("/analisis", json=captura("L-OK")).json()
    assert r["evaluado"] is True and FORMATO.match(r["codigo_trazabilidad"])
    assert VINO_NORMAL  # (el modelo no cambió: mismas 11 variables)
