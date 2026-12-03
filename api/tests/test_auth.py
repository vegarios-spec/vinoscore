"""Inicio de sesión con roles: 401/403, identidad tomada del token y aislamiento por cuenta y por entorno."""
from __future__ import annotations

import time
import uuid

import httpx
import jwt
import pytest

from api import auth, config, usuarios
from api.db import SessionLocal
from api.models import Analisis, Lote
from api.tests.conftest import VINO_NORMAL

ClienteReal = usuarios.ClienteSupabase
SECRETO = "secreto-solo-para-pruebas-de-vinoscore-0123456789"
URL = "https://proyecto-de-prueba.supabase.co"


@pytest.fixture(autouse=True)
def con_sesion(monkeypatch):
    monkeypatch.setattr(config, "AUTH_MODE", "supabase")
    monkeypatch.setattr(config, "SUPABASE_URL", URL)
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", SECRETO)
    monkeypatch.setattr(config, "SUPABASE_SERVICE_ROLE_KEY", "llave-de-servicio-de-prueba")


def token(rol="enologa", *, demo=False, nombre=None, sub=None, correo=None, exp=3600, secreto=SECRETO,
          aud="authenticated", iss=f"{URL}/auth/v1", app=None, user_meta=None, alg="HS256") -> str:
    sub = sub or str(uuid.uuid4())
    app_md = app if app is not None else {"rol": rol, "demo": demo, **({"nombre": nombre} if nombre else {})}
    datos = {"sub": sub, "aud": aud, "iss": iss, "exp": int(time.time()) + exp, "email": correo or f"{rol}@prueba.test",
             "app_metadata": app_md, "user_metadata": user_meta or {}}
    return jwt.encode(datos, secreto, algorithm=alg)


def h(t: str) -> dict:
    return {"Authorization": f"Bearer {t}"}


def guardado(modelo, **filtros):
    """La fila tal como quedó en la base de datos."""
    with SessionLocal() as db:
        return db.query(modelo).filter_by(**filtros).one()


def captura(codigo="L-001", **extra):
    return {"codigo": codigo, "tanque": "T-01", **VINO_NORMAL, **extra}


# ------------------------------------------------------------------ 401: no hay sesión válida
@pytest.mark.parametrize("ruta", ["/lotes", "/resumen", "/configuracion", "/yo", "/exportar.csv", "/parcelas"])
def test_sin_token_es_401(client, ruta):
    r = client.get(ruta)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_salud_sigue_publica(client):
    assert client.get("/salud").status_code == 200


@pytest.mark.parametrize("t", [
    token(exp=-3600),                                   # vencido
    token(secreto="otro-secreto-distinto-de-32-bytes-o-mas-xx"),  # firma ajena
    token(aud="anon"),                                  # destinatario equivocado
    token(iss="https://otro-proyecto.supabase.co/auth/v1"),  # emisor equivocado
    "esto-no-es-un-jwt",
])
def test_token_invalido_es_401(client, t):
    assert client.get("/lotes", headers=h(t)).status_code == 401


def test_token_sin_firma_alg_none_es_401(client):
    sin_firma = jwt.encode({"sub": "x", "aud": "authenticated", "iss": f"{URL}/auth/v1",
                            "exp": int(time.time()) + 600, "app_metadata": {"rol": "admin"}}, None, algorithm="none")
    assert client.get("/lotes", headers=h(sin_firma)).status_code == 401


def test_esquema_distinto_de_bearer_es_401(client):
    assert client.get("/lotes", headers={"Authorization": f"Basic {token()}"}).status_code == 401


def test_hs256_sin_secreto_configurado_es_401(client, monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", "")
    assert client.get("/lotes", headers=h(token())).status_code == 401


# ------------------------------------------------------------------ 403: sesión sin permiso
def test_cuenta_sin_rol_es_403(client):
    assert client.get("/lotes", headers=h(token(app={}))).status_code == 403


def test_el_rol_en_user_metadata_no_vale(client):
    """user_metadata la edita cada usuario: dar permisos desde ahí sería un hueco de seguridad."""
    t = token(app={}, user_meta={"rol": "admin"})
    assert client.get("/lotes", headers=h(t)).status_code == 403


def test_rol_inventado_es_403(client):
    assert client.get("/lotes", headers=h(token(app={"rol": "superusuario"}))).status_code == 403


MATRIZ = [
    # (método, ruta, cuerpo, roles que SÍ pueden)
    ("post", "/analisis", lambda: captura("M-1"), {"enologa"}),
    ("post", "/lotes", lambda: {"tanque": "T-09"}, {"enologa"}),
    ("post", "/decisiones", lambda: {"lote_id": 1, "decision": "Estándar"}, {"direccion"}),
    ("put", "/configuracion", lambda: {"umbral_activo": 0.4, "costo_falso_premium": 10, "costo_bueno_perdido": 5},
     {"direccion"}),
    ("get", "/lotes", None, {"enologa", "direccion", "consulta", "admin"}),
    ("get", "/resumen", None, {"enologa", "direccion", "consulta", "admin"}),
    ("get", "/configuracion", None, {"enologa", "direccion", "consulta", "admin"}),
    ("get", "/perilla", None, {"enologa", "direccion", "consulta", "admin"}),
    ("get", "/usuarios", None, {"admin"}),
]


@pytest.mark.parametrize("metodo,ruta,cuerpo,permitidos", MATRIZ, ids=[f"{m} {r}" for m, r, *_ in MATRIZ])
def test_matriz_de_roles(client, metodo, ruta, cuerpo, permitidos, monkeypatch):
    monkeypatch.setattr(usuarios, "ClienteSupabase", lambda: _cliente_falso())
    for rol in ("enologa", "direccion", "consulta", "admin"):
        r = getattr(client, metodo)(ruta, headers=h(token(rol)), **({"json": cuerpo()} if cuerpo else {}))
        if rol in permitidos:
            assert r.status_code != 403 and r.status_code != 401, (rol, r.status_code, r.text)
        else:
            assert r.status_code == 403, (rol, r.status_code, r.text)


def test_consulta_es_solo_lectura(client):
    t = h(token("consulta"))
    assert client.post("/analisis", json=captura(), headers=t).status_code == 403
    assert client.post("/catas", json={"codigo": "L", "calificacion_global": 5}, headers=t).status_code == 403
    assert client.post("/lotes/1/eventos", json={"etapa": "fermentacion"}, headers=t).status_code == 403
    assert client.patch("/lotes/1", json={"estilo": "x"}, headers=t).status_code == 403
    assert client.put("/parcelas/1", json={"codigo": "M1"}, headers=t).status_code == 403
    assert client.get("/lotes", headers=t).status_code == 200


# ------------------------------------------------------------------ identidad desde el token
def test_capturado_por_sale_del_usuario_no_del_cuerpo(client):
    t = h(token("enologa", nombre="Valentina Pérez"))
    r = client.post("/analisis", json=captura("I-1", capturado_por="Alguien Falso"), headers=t)
    assert r.status_code == 201, r.text
    a = guardado(Analisis, id=r.json()["analisis_id"])
    assert a.capturado_por == "Valentina Pérez"
    assert a.usuario_id is not None
    assert guardado(Lote, id=r.json()["lote_id"]).usuario_id == a.usuario_id


def test_quien_de_la_decision_sale_del_usuario(client):
    lote_id = client.post("/analisis", json=captura("D-1"), headers=h(token("enologa"))).json()["lote_id"]
    r = client.post("/decisiones", json={"lote_id": lote_id, "decision": "Premium", "quien": "Otro"},
                    headers=h(token("direccion", nombre="Sergio García")))
    assert r.status_code == 201, r.text
    assert r.json()["quien"] == "Sergio García"


def test_catador_y_configuracion_usan_la_identidad(client):
    enologa = h(token("enologa", nombre="Valentina"))
    lote_id = client.post("/analisis", json=captura("C-1"), headers=enologa).json()["lote_id"]
    cata = client.post("/catas", json={"lote_id": lote_id, "catador": "Falso", "calificacion_global": 7}, headers=enologa)
    assert cata.status_code == 201, cata.text
    assert cata.json()["catador"] == "Valentina"
    cfg = client.put("/configuracion", json={"umbral_activo": 0.4, "costo_falso_premium": 10, "costo_bueno_perdido": 5,
                                             "actualizado_por": "Falso"}, headers=h(token("direccion", nombre="Sergio")))
    assert cfg.status_code == 200, cfg.text
    assert cfg.json()["actualizado_por"] == "Sergio"


def test_sin_nombre_se_usa_el_correo(client):
    t = h(token(app={"rol": "enologa"}, correo="vale@bodega.test"))
    r = client.post("/analisis", json=captura("N-1"), headers=t)
    assert guardado(Analisis, id=r.json()["analisis_id"]).capturado_por == "vale"


def test_yo_dice_quien_eres_y_que_puedes(client):
    r = client.get("/yo", headers=h(token("direccion", nombre="Sergio")))
    assert r.json() | {"id": None} == {
        "id": None, "nombre": "Sergio", "correo": "direccion@prueba.test", "rol": "direccion", "demo": False,
        "con_sesion": True, "puede": {"capturar": False, "decidir": True, "administrar": False}}


# ------------------------------------------------------------------ cada enóloga ve solo sus lotes
def test_la_enologa_solo_ve_sus_lotes(client):
    a, b = h(token("enologa", nombre="Ana")), h(token("enologa", nombre="Beto"))
    la = client.post("/analisis", json=captura("LOTE-A"), headers=a).json()["lote_id"]
    lb = client.post("/analisis", json=captura("LOTE-B"), headers=b).json()["lote_id"]

    assert [x["codigo"] for x in client.get("/lotes", headers=a).json()] == ["LOTE-A"]
    assert [x["codigo"] for x in client.get("/lotes", headers=b).json()] == ["LOTE-B"]
    assert client.get(f"/lotes/{la}", headers=a).status_code == 200
    # Lote ajeno: es como si no existiera (404, no 403, para no revelar que existe).
    assert client.get(f"/lotes/{lb}", headers=a).status_code == 404
    assert client.get(f"/lotes/{lb}/catas", headers=a).status_code == 404
    assert client.patch(f"/lotes/{lb}", json={"estilo": "x"}, headers=a).status_code == 404
    assert client.post(f"/lotes/{lb}/eventos", json={"etapa": "fermentacion"}, headers=a).status_code == 404
    assert client.post("/catas", json={"lote_id": lb, "calificacion_global": 6}, headers=a).status_code == 404
    # No puede agregar análisis al lote de otra por su código de trazabilidad.
    traz = client.get(f"/lotes/{lb}", headers=b).json()["codigo_trazabilidad"]
    assert client.post("/analisis", json=captura(None, codigo_trazabilidad=traz), headers=a).status_code == 404
    # Ni apropiárselo repitiendo el nombre.
    assert client.post("/analisis", json=captura("LOTE-B"), headers=a).status_code == 409


def test_direccion_consulta_y_admin_ven_todos_los_lotes_reales(client):
    client.post("/analisis", json=captura("LOTE-A"), headers=h(token("enologa")))
    client.post("/analisis", json=captura("LOTE-B"), headers=h(token("enologa")))
    for rol in ("direccion", "consulta", "admin"):
        assert len(client.get("/lotes", headers=h(token(rol))).json()) == 2, rol
        assert client.get("/resumen", headers=h(token(rol))).json()["lotes_semana"] == 2, rol
        assert client.get("/exportar.csv", headers=h(token(rol))).text.count("LOTE-") == 2, rol


def test_direccion_decide_sobre_lotes_de_cualquier_enologa(client):
    lote = client.post("/analisis", json=captura("X-1"), headers=h(token("enologa"))).json()["lote_id"]
    assert client.post("/decisiones", json={"lote_id": lote, "decision": "Estándar"},
                       headers=h(token("direccion"))).status_code == 201


# ------------------------------------------------------------------ demo separada de lo real
def test_los_datos_demo_y_los_reales_no_se_mezclan(client):
    real = h(token("enologa", nombre="Real"))
    demo = h(token("enologa", demo=True, nombre="Demo"))
    sergio_real, sergio_demo = h(token("direccion")), h(token("direccion", demo=True))
    lr = client.post("/analisis", json=captura("REAL-1"), headers=real).json()["lote_id"]
    ld = client.post("/analisis", json=captura("DEMO-X"), headers=demo).json()["lote_id"]

    assert [x["codigo"] for x in client.get("/lotes", headers=sergio_real).json()] == ["REAL-1"]
    assert [x["codigo"] for x in client.get("/lotes", headers=sergio_demo).json()] == ["DEMO-X"]
    assert client.get(f"/lotes/{ld}", headers=sergio_real).status_code == 404
    assert client.get(f"/lotes/{lr}", headers=sergio_demo).status_code == 404
    assert client.post("/decisiones", json={"lote_id": lr, "decision": "Premium"}, headers=sergio_demo).status_code == 404
    assert "REAL-1" not in client.get("/exportar.csv", headers=sergio_demo).text
    assert client.get("/resumen", headers=sergio_demo).json()["lotes_semana"] == 1
    # El lote demo queda marcado como demo en la base.
    assert client.get(f"/lotes/{ld}", headers=sergio_demo).json()["es_demo"] is True


def test_el_espacio_demo_es_compartido_entre_cuentas_demo(client):
    """La enóloga demo y Sergio demo ven los mismos lotes DEMO (también los sembrados, que no tienen dueño)."""
    client.post("/analisis", json=captura("DEMO-1"), headers=h(token("enologa", demo=True, nombre="demo-enologa")))
    otra = h(token("enologa", demo=True, nombre="otra"))
    assert [x["codigo"] for x in client.get("/lotes", headers=otra).json()] == ["DEMO-1"]


def test_la_regla_de_decision_demo_no_toca_la_real(client):
    sergio, demo = h(token("direccion")), h(token("direccion", demo=True))
    antes = client.get("/configuracion", headers=sergio).json()["umbral_activo"]
    r = client.put("/configuracion", json={"umbral_activo": 0.11, "costo_falso_premium": 99, "costo_bueno_perdido": 1},
                   headers=demo)
    assert r.status_code == 200
    assert client.get("/configuracion", headers=demo).json()["umbral_activo"] == 0.11
    assert client.get("/configuracion", headers=sergio).json()["umbral_activo"] == antes


def test_el_modo_demo_no_toca_las_parcelas_reales(client):
    demo = h(token("direccion", demo=True))
    assert client.get("/parcelas", headers=demo).json() == []
    assert client.post("/parcelas", json={"codigo": "M01", "nombre": "x"}, headers=demo).status_code == 403
    real = h(token("direccion"))
    assert client.post("/parcelas", json={"codigo": "M01", "nombre": "x"}, headers=real).status_code in (200, 201)
    assert client.get("/parcelas", headers=demo).json() == []
    assert len(client.get("/parcelas", headers=real).json()) == 1


def test_un_lote_demo_no_se_enlaza_con_melgas_reales(client):
    client.post("/parcelas", json={"codigo": "M03", "nombre": "Malbec", "variedad": "Malbec"},
                headers=h(token("direccion")))
    r = client.post("/analisis", json=captura("DEMO-M", melga="M3"), headers=h(token("enologa", demo=True)))
    ficha = client.get(f"/lotes/{r.json()['lote_id']}", headers=h(token("direccion", demo=True))).json()
    assert ficha["variedad"] is None


# ------------------------------------------------------------------ administración de usuarios
def _cliente_falso(usuarios_existentes=None, registro=None):
    """Un ClienteSupabase cuyo servidor es un transporte simulado (no sale a internet)."""
    base = {"u1": {"id": "u1", "email": "vale@bodega.test", "app_metadata": {"rol": "enologa", "nombre": "Vale"}}}
    base.update(usuarios_existentes or {})
    llamadas = registro if registro is not None else []

    def manejar(req: httpx.Request) -> httpx.Response:
        llamadas.append((req.method, req.url.path, req.read().decode()))
        assert req.headers["apikey"] == "llave-de-servicio-de-prueba"
        ruta = req.url.path.removeprefix("/auth/v1/admin")
        if req.method == "GET" and ruta == "/users":
            return httpx.Response(200, json={"users": list(base.values())})
        if req.method == "GET" and ruta.startswith("/users/"):
            u = base.get(ruta.rsplit("/", 1)[1])
            return httpx.Response(200, json=u) if u else httpx.Response(404, json={"msg": "no"})
        if req.method == "POST" and ruta == "/users":
            import json as _j
            cuerpo = _j.loads(req.read())
            if cuerpo["email"] == "repetido@bodega.test":
                return httpx.Response(422, json={"msg": "A user with this email address has already been registered"})
            nuevo = {"id": "nuevo", "email": cuerpo["email"], "app_metadata": cuerpo["app_metadata"]}
            base["nuevo"] = nuevo
            return httpx.Response(200, json=nuevo)
        if req.method == "PUT" and ruta.startswith("/users/"):
            import json as _j
            cuerpo = _j.loads(req.read())
            u = dict(base[ruta.rsplit("/", 1)[1]])
            u["app_metadata"] = cuerpo["app_metadata"]
            if "ban_duration" in cuerpo:
                u["banned_until"] = None if cuerpo["ban_duration"] == "none" else "2126-01-01T00:00:00Z"
            return httpx.Response(200, json=u)
        return httpx.Response(500)

    return ClienteReal(httpx.MockTransport(manejar))


@pytest.fixture()
def admin_api(monkeypatch):
    registro: list = []
    monkeypatch.setattr(usuarios, "ClienteSupabase", lambda: _cliente_falso(registro=registro))
    return registro


def test_admin_lista_y_crea_usuarios(client, admin_api):
    admin = h(token("admin"))
    lista = client.get("/usuarios", headers=admin).json()
    assert lista[0]["correo"] == "vale@bodega.test" and lista[0]["rol"] == "enologa"

    r = client.post("/usuarios", headers=admin, json={
        "correo": "nuevo@bodega.test", "nombre": "Nuevo", "rol": "consulta", "contrasena": "una-clave-larga-1"})
    assert r.status_code == 201, r.text
    assert r.json()["rol"] == "consulta" and r.json()["demo"] is False
    # El rol viaja en app_metadata (no editable por el usuario), no en user_metadata.
    enviado = [c for c in admin_api if c[0] == "POST"][0][2]
    assert '"app_metadata"' in enviado and '"user_metadata"' not in enviado


def test_admin_crear_usuario_valida_datos(client, admin_api):
    admin = h(token("admin"))
    base = {"correo": "n@bodega.test", "nombre": "N", "rol": "consulta", "contrasena": "una-clave-larga-1"}
    assert client.post("/usuarios", headers=admin, json={**base, "rol": "dueño"}).status_code == 422
    assert client.post("/usuarios", headers=admin, json={**base, "contrasena": "corta"}).status_code == 422
    assert client.post("/usuarios", headers=admin, json={**base, "correo": "sin-arroba"}).status_code == 422
    assert client.post("/usuarios", headers=admin, json={**base, "correo": "repetido@bodega.test"}).status_code == 422


def test_admin_cambia_rol_y_desactiva(client, admin_api):
    admin = h(token("admin"))
    r = client.patch("/usuarios/u1", headers=admin, json={"rol": "direccion", "demo": True})
    assert r.status_code == 200, r.text
    assert r.json()["rol"] == "direccion" and r.json()["demo"] is True and r.json()["nombre"] == "Vale"
    assert client.patch("/usuarios/u1", headers=admin, json={"activo": False}).json()["activo"] is False
    assert client.patch("/usuarios/no-existe", headers=admin, json={"rol": "consulta"}).status_code == 404
    assert client.patch("/usuarios/u1", headers=admin, json={"campo_raro": 1}).status_code == 422


def test_el_admin_no_puede_quitarse_su_propio_acceso(client, admin_api):
    yo = str(uuid.uuid4())
    admin = h(token("admin", sub=yo))
    assert client.patch(f"/usuarios/{yo}", headers=admin, json={"rol": "consulta"}).status_code == 409
    assert client.patch(f"/usuarios/{yo}", headers=admin, json={"activo": False}).status_code == 409


def test_sin_llave_de_servicio_la_administracion_avisa(client, monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_SERVICE_ROLE_KEY", "")
    r = client.get("/usuarios", headers=h(token("admin")))
    assert r.status_code == 503


# ------------------------------------------------------------------ configuración segura al arrancar
def test_produccion_no_arranca_sin_inicio_de_sesion(monkeypatch):
    monkeypatch.setattr(config, "AUTH_MODE", "off")
    monkeypatch.setattr(config, "ENTORNO", "produccion")
    with pytest.raises(auth.ConfiguracionAuthInvalida, match="abierta a cualquiera"):
        auth.validar_configuracion()


def test_modo_invalido_o_sin_url_no_arranca(monkeypatch):
    monkeypatch.setattr(config, "AUTH_MODE", "magia")
    with pytest.raises(auth.ConfiguracionAuthInvalida):
        auth.validar_configuracion()
    monkeypatch.setattr(config, "AUTH_MODE", "supabase")
    monkeypatch.setattr(config, "SUPABASE_URL", "")
    with pytest.raises(auth.ConfiguracionAuthInvalida):
        auth.validar_configuracion()


def test_modo_local_sigue_sin_pedir_sesion(client, monkeypatch):
    monkeypatch.setattr(config, "AUTH_MODE", "off")
    monkeypatch.setattr(config, "ENTORNO", "local")
    monkeypatch.setattr(config, "SUPABASE_URL", "")
    r = client.post("/analisis", json=captura("LOCAL-1", capturado_por="Enóloga"))
    assert r.status_code == 201
    assert client.get("/yo").json()["con_sesion"] is False
    # Sin Supabase no hay cuentas que administrar: avisa en lugar de fallar.
    assert client.get("/usuarios").status_code == 503
