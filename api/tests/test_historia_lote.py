"""Historia del lote: línea de tiempo, eventos de proceso, almacenamiento, parcelas y demo."""
from datetime import datetime, timedelta

from api import sembrar_demo
from api.db import SessionLocal
from api.models import Lote


def _hace(dias: float) -> str:
    return (datetime.now().replace(microsecond=0) - timedelta(days=dias)).isoformat()


def test_la_linea_de_tiempo_junta_proceso_analisis_cata_almacenamiento_y_decision_en_orden(client, captura):
    lote = client.post("/lotes", json={"codigo": "L-FLUJO", "variedad": "Malbec", "anada": 2027, "melga": "M03",
                                       "etapa": "vendimia", "fecha": _hace(60), "responsable": "Enóloga"}).json()
    lid = lote["id"]
    client.post(f"/lotes/{lid}/eventos", json={"etapa": "fermentacion", "fecha": _hace(50), "recipiente": "Tanque T-03"})
    client.post("/analisis", json=captura("L-FLUJO", fecha=_hace(40), etapa="fermentacion"))
    client.post(f"/lotes/{lid}/eventos", json={"etapa": "crianza", "fecha": _hace(30), "recipiente": "Barrica B-12"})
    client.post("/catas", json={"lote_id": lid, "calificacion_global": 8, "fecha": _hace(20), "catador": "Enóloga"})
    client.post("/decisiones", json={"lote_id": lid, "decision": "Premium", "quien": "Sergio"})  # ahora
    client.post(f"/lotes/{lid}/eventos", json={"etapa": "embotellado", "fecha": _hace(1)})
    client.post(f"/lotes/{lid}/almacenamiento", json={"fecha": _hace(0.04), "temperatura": 14, "luz": "oscuro",
                                                      "oxigeno_disuelto": 0.4, "tipo_cierre": "corcho natural"})
    ficha = client.get(f"/lotes/{lid}").json()
    linea = ficha["linea_tiempo"]
    assert [(i["tipo"], i["titulo"]) for i in linea] == [
        ("proceso", "Vendimia"),
        ("proceso", "Fermentación"),
        ("analisis", "Análisis en fermentación"),
        ("proceso", "Crianza"),
        ("cata", "Cata: 8 de 10"),
        ("proceso", "Embotellado"),
        ("almacenamiento", "Almacenamiento"),
        ("decision", "Decisión: Premium"),
    ]
    fechas = [i["fecha"] for i in linea]
    assert fechas == sorted(fechas)  # siempre en orden cronológico
    assert ficha["estado"] == "embotellado"
    almacen = next(i for i in linea if i["tipo"] == "almacenamiento")
    assert "14 °C" in almacen["detalle"] and "Luz: oscuro" in almacen["detalle"] and "0.4 mg/L" in almacen["detalle"]
    assert "corcho natural" in almacen["detalle"]
    proceso = next(i for i in linea if i["titulo"] == "Crianza")
    assert "Barrica B-12" in proceso["detalle"]


def test_el_orden_es_estable_cuando_todo_ocurre_el_mismo_segundo(client, captura):
    r = client.post("/analisis", json=captura("L-MISMO", etapa="vendimia", variedad="Malbec")).json()
    client.post("/catas", json={"lote_id": r["lote_id"], "calificacion_global": 6})
    client.post("/decisiones", json={"lote_id": r["lote_id"], "decision": "Mandar a cata"})
    tipos = [i["tipo"] for i in client.get(f"/lotes/{r['lote_id']}").json()["linea_tiempo"]]
    assert tipos == ["proceso", "analisis", "cata", "decision"]


def test_al_crear_el_lote_desde_la_captura_queda_su_alta_en_la_historia(client, captura):
    r = client.post("/analisis", json=captura("L-ALTA", etapa="fermentacion", capturado_por="Ana")).json()
    linea = client.get(f"/lotes/{r['lote_id']}").json()["linea_tiempo"]
    assert linea[0]["tipo"] == "proceso" and linea[0]["titulo"] == "Fermentación"
    assert "Responsable: Ana" in linea[0]["detalle"] and "Alta del lote" in linea[0]["detalle"]


def test_un_analisis_de_una_etapa_posterior_hace_avanzar_el_lote(client, captura):
    r = client.post("/analisis", json=captura("L-AVANZA", etapa="fermentacion")).json()
    lid = r["lote_id"]
    client.post("/analisis", json=captura("L-AVANZA", etapa="malolactica"))
    assert client.get(f"/lotes/{lid}").json()["estado"] == "malolactica"
    # Una muestra de una etapa anterior no lo hace retroceder ni duplica el evento.
    client.post("/analisis", json=captura("L-AVANZA", etapa="fermentacion"))
    ficha = client.get(f"/lotes/{lid}").json()
    assert ficha["estado"] == "malolactica"
    assert [i["titulo"] for i in ficha["linea_tiempo"] if i["tipo"] == "proceso"] == ["Fermentación", "Maloláctica"]


def test_un_evento_viejo_no_cambia_el_estado_actual(client):
    lid = client.post("/lotes", json={"etapa": "crianza", "fecha": _hace(1)}).json()["id"]
    client.post(f"/lotes/{lid}/eventos", json={"etapa": "vendimia", "fecha": _hace(90)})
    assert client.get(f"/lotes/{lid}").json()["estado"] == "crianza"


def test_eventos_y_almacenamiento_validan(client):
    lid = client.post("/lotes", json={}).json()["id"]
    assert client.post(f"/lotes/{lid}/eventos", json={"etapa": "cosecha"}).status_code == 422
    assert client.post("/lotes/999/eventos", json={"etapa": "crianza"}).status_code == 404
    assert client.post(f"/lotes/{lid}/almacenamiento", json={}).status_code == 422
    assert client.post(f"/lotes/{lid}/almacenamiento", json={"temperatura": 500}).status_code == 422
    assert client.post(f"/lotes/{lid}/almacenamiento", json={"oxigeno_disuelto": -1}).status_code == 422


def test_la_decision_guarda_la_version_del_modelo(client, captura, captura_incompleta):
    evaluado = client.post("/analisis", json=captura("L-V1")).json()
    d = client.post("/decisiones", json={"lote_id": evaluado["lote_id"], "decision": "Premium"}).json()
    assert d["version_modelo"] == evaluado["version_modelo"]
    ficha = client.get(f"/lotes/{evaluado['lote_id']}").json()
    assert ficha["decisiones"][0]["version_modelo"] == evaluado["version_modelo"]
    decision = next(i for i in ficha["linea_tiempo"] if i["tipo"] == "decision")
    assert f"Modelo {evaluado['version_modelo']}" in decision["detalle"]
    # Sin evaluación no hubo modelo detrás de la decisión: no se inventa una versión.
    sin = client.post("/analisis", json=captura_incompleta("L-V0")).json()
    d2 = client.post("/decisiones", json={"lote_id": sin["lote_id"], "decision": "Mandar a cata"}).json()
    assert d2["version_modelo"] is None


def test_corregir_estado_destino_y_estilo(client):
    lid = client.post("/lotes", json={"variedad": "Syrah", "anada": 2027}).json()["id"]
    r = client.patch(f"/lotes/{lid}", json={"estado": "vendido", "destino_propuesto": "reserva", "estilo": "Joven"})
    assert r.status_code == 200
    ficha = r.json()
    assert (ficha["estado"], ficha["destino_propuesto"], ficha["estilo"]) == ("vendido", "reserva", "Joven")
    assert client.patch(f"/lotes/{lid}", json={"estado": "regalado"}).status_code == 422
    assert client.patch(f"/lotes/{lid}", json={"destino_propuesto": "basura"}).status_code == 422
    assert client.patch(f"/lotes/{lid}", json={"melga": "M09"}).status_code == 404  # esa melga no existe


def test_parcelas_y_campanias_del_vinedo(client):
    p = client.post("/parcelas", json={"codigo": "m3", "hectareas": 1.5, "valle": "Tulum",
                                       "tipo_suelo": "franco arenoso", "variedad": "Malbec",
                                       "anio_plantacion": 2027}).json()
    assert p["codigo"] == "M03"
    assert client.post("/parcelas", json={"codigo": "M03"}).status_code == 409  # ya existe
    assert client.post("/parcelas", json={"codigo": "###"}).status_code == 422
    assert client.post("/parcelas", json={"codigo": "M04", "hectareas": 0}).status_code == 422
    # La campaña: todo es opcional.
    c = client.put(f"/parcelas/{p['id']}/campanias/2028", json={}).json()
    assert c["anada"] == 2028 and c["riego_horas"] is None and c["fungicidas"] is None
    c = client.put(f"/parcelas/{p['id']}/campanias/2028", json={
        "riego_horas": 120.5, "derecho_agua": "turno 2", "temperatura_media": 21.3, "viento": "Zonda en enero",
        "fertilizante": "compost", "fungicidas": "azufre"}).json()
    assert c["riego_horas"] == 120.5 and c["viento"] == "Zonda en enero"
    assert len(client.get(f"/parcelas/{p['id']}/campanias").json()) == 1  # se reemplazó, no se duplicó
    assert client.put(f"/parcelas/{p['id']}/campanias/1800", json={}).status_code == 422
    assert client.put("/parcelas/999/campanias/2028", json={}).status_code == 404
    editada = client.put(f"/parcelas/{p['id']}", json={"codigo": "M03", "hectareas": 2.0}).json()
    assert editada["hectareas"] == 2.0
    assert [x["codigo"] for x in client.get("/parcelas").json()] == ["M03"]


def test_el_catalogo_trae_lo_que_necesitan_las_pantallas(client):
    c = client.get("/catalogos").json()
    assert [e["clave"] for e in c["etapas"]] == ["vendimia", "fermentacion", "malolactica", "crianza",
                                                  "filtrado", "embotellado"]
    assert c["estados"][-1] == {"clave": "vendido", "nombre": "Vendido"}
    assert c["tipos_vino"] == ["tinto", "blanco", "rosado"]
    assert [o["clave"] for o in c["otros_analisis"]] == [
        "acidez_total", "glucosa_fructosa", "acido_malico", "acido_lactico", "glicerol", "temperatura_muestra"]
    assert any(v["nombre"] == "Malbec" and v["abreviatura"] == "MAL" for v in c["variedades"])
    assert c["trazabilidad"]["ejemplo"] == "TUL-27-MAL-M03-001"


def test_los_lotes_demo_quedan_como_blanco_anada_desconocida_region_base_publica(client):
    n = sembrar_demo.sembrar()
    assert n == 30
    lotes = client.get("/lotes").json()
    assert len(lotes) == 30
    codigos = sorted(l["codigo_trazabilidad"] for l in lotes)
    assert codigos[0] == "BPU-00-XXX-M00-001" and codigos[-1] == "BPU-00-XXX-M00-030"
    assert len(set(codigos)) == 30
    for l in lotes:
        assert l["tipo_vino"] == "blanco" and l["anada"] is None and l["variedad"] is None
        assert l["mensaje_evaluacion"] is None and l["probabilidad"] is not None  # siguen evaluados
    ficha = client.get(f"/lotes/{lotes[0]['id']}").json()
    assert ficha["region"] == "base pública"
    decididos = [l for l in lotes if l["decision_actual"]]
    assert len(decididos) == 3
    d = client.get(f"/lotes/{decididos[0]['id']}").json()["decisiones"][0]
    assert d["version_modelo"]
    # Volver a sembrar reemplaza la demo sin chocar con el consecutivo.
    assert sembrar_demo.sembrar() == 30
    assert len({l["codigo_trazabilidad"] for l in client.get("/lotes").json()}) == 30


def test_la_demo_no_toca_lotes_propios(client, captura):
    client.post("/analisis", json=captura("L-PROPIO", variedad="Malbec", anada=2027, melga="M03"))
    sembrar_demo.sembrar()
    with SessionLocal() as db:
        propio = db.query(Lote).filter(Lote.codigo == "L-PROPIO").one()
        assert propio.codigo_trazabilidad == "TUL-27-MAL-M03-001" and not propio.es_demo


def test_el_csv_trae_identidad_y_el_aviso_de_evaluacion(client, captura, captura_incompleta):
    client.post("/analisis", json=captura("L-A", variedad="Malbec", anada=2027, melga="M03", etapa="crianza"))
    client.post("/analisis", json=captura_incompleta("L-B"))
    texto = client.get("/exportar.csv").text.lstrip("﻿").strip().splitlines()
    cab = texto[0].split(",")
    filas = {f.split(",")[0]: f.split(",") for f in texto[1:]}
    assert filas["L-A"][cab.index("Variedad")] == "Malbec"
    assert filas["L-A"][cab.index("Añada")] == "2027"
    assert filas["L-A"][cab.index("Tipo de vino")] == "tinto"
    assert filas["L-A"][cab.index("Estado")] == "Crianza"
    assert filas["L-B"][cab.index("Probabilidad")] == ""
    assert filas["L-B"][cab.index("Aviso de evaluación")] == "Sin evaluación: faltan 3 variables del modelo"
