"""Quién hace cada petición y qué puede hacer.

Con Supabase Auth cada petición trae `Authorization: Bearer <JWT>`. Aquí se valida la firma, la
vigencia, el emisor y el destinatario, y de las `app_metadata` del token salen el rol y si la
cuenta es de demostración. `app_metadata` solo la puede cambiar el administrador (con la llave de
servicio); `user_metadata`, en cambio, la puede editar cualquier usuario, así que NUNCA se usa
para dar permisos.

Roles:
    enologa    captura lotes, análisis y catas; ve solo sus lotes
    direccion  ve todo, decide y cambia la regla de decisión (Sergio)
    consulta   solo lectura (familia)
    admin      ve todo y gestiona usuarios

Cuentas de demostración (`demo: true`): ven y crean solo datos DEMO; las demás, solo datos reales.

Sin inicio de sesión (AUTH_MODE=off: computadora local y pruebas) todos son el "dueño local": sin
restricciones, y los nombres siguen viniendo del cuerpo de la petición como antes.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, Request
from jwt import PyJWKClient

from . import config

log = logging.getLogger("vinoscore.auth")

ROLES = ("enologa", "direccion", "consulta", "admin")
NOMBRE_ROL = {"enologa": "enóloga", "direccion": "dirección", "consulta": "consulta", "admin": "administración"}

# Quién puede qué (se usa en main.py con `requiere(...)`).
LEER = ROLES
CAPTURAR = ("enologa",)
DECIDIR = ("direccion",)
ESCRIBIR_PARCELAS = ("enologa", "direccion")
ADMINISTRAR = ("admin",)


@dataclass(frozen=True)
class Usuario:
    id: str
    nombre: str
    rol: str
    demo: bool = False
    correo: str = ""
    local: bool = False  # AUTH_MODE=off: sin restricciones

    @property
    def etiqueta(self) -> str:
        return self.nombre or self.correo or "Sin nombre"


USUARIO_LOCAL = Usuario(id="local", nombre="", rol="local", demo=False, local=True)


class ConfiguracionAuthInvalida(RuntimeError):
    """Falta algo para validar sesiones: se detecta al arrancar, no en la primera petición."""


def validar_configuracion() -> None:
    if config.AUTH_MODE not in ("off", "supabase"):
        raise ConfiguracionAuthInvalida(f"AUTH_MODE debe ser 'off' o 'supabase', no {config.AUTH_MODE!r}.")
    if config.AUTH_MODE == "off":
        if config.ENTORNO == "produccion":
            raise ConfiguracionAuthInvalida(
                "ENTORNO=produccion no permite AUTH_MODE=off: la API quedaría abierta a cualquiera. "
                "Define SUPABASE_URL (y AUTH_MODE=supabase).")
        if config.DATABASE_URL.startswith("postgresql"):
            log.warning("AUTH_MODE=off con PostgreSQL: cualquiera que llegue a la API puede leer y escribir.")
        return
    if not config.SUPABASE_URL:
        raise ConfiguracionAuthInvalida("AUTH_MODE=supabase necesita SUPABASE_URL.")


# ------------------------------------------------------------------ validar JWT
@lru_cache(maxsize=1)
def _jwks() -> PyJWKClient:
    return PyJWKClient(f"{config.SUPABASE_URL}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=600)


def _clave_para(token: str, alg: str):
    if alg == "HS256":
        if not config.SUPABASE_JWT_SECRET:
            raise jwt.InvalidTokenError("El servidor no tiene SUPABASE_JWT_SECRET para validar este token.")
        return config.SUPABASE_JWT_SECRET
    if alg in ("ES256", "RS256", "EdDSA"):
        return _jwks().get_signing_key_from_jwt(token).key
    raise jwt.InvalidTokenError(f"Algoritmo de firma no permitido: {alg}")


def decodificar(token: str) -> dict:
    """Los datos del token si es válido; `jwt.PyJWTError` si no."""
    alg = jwt.get_unverified_header(token).get("alg", "")
    return jwt.decode(
        token, _clave_para(token, alg), algorithms=[alg], audience="authenticated",
        issuer=f"{config.SUPABASE_URL}/auth/v1", leeway=10, options={"require": ["exp", "sub"]},
    )


def usuario_de_claims(claims: dict) -> Usuario | None:
    """El usuario según el token, o None si la cuenta todavía no tiene un rol válido."""
    app = claims.get("app_metadata") or {}
    rol = app.get("rol")
    if rol not in ROLES:
        return None
    meta = claims.get("user_metadata") or {}
    correo = str(claims.get("email") or "")
    nombre = str(app.get("nombre") or meta.get("nombre") or correo.split("@")[0]).strip()[:80]
    return Usuario(id=str(claims["sub"]), nombre=nombre, rol=rol, demo=app.get("demo") is True, correo=correo)


def _no_autenticado(mensaje: str) -> HTTPException:
    return HTTPException(401, mensaje, headers={"WWW-Authenticate": "Bearer"})


# ------------------------------------------------------------------ dependencias
def usuario_actual(request: Request) -> Usuario:
    if config.AUTH_MODE == "off":
        return USUARIO_LOCAL
    cabecera = request.headers.get("Authorization", "")
    esquema, _, token = cabecera.partition(" ")
    if esquema.lower() != "bearer" or not token.strip():
        raise _no_autenticado("Inicia sesión para continuar.")
    try:
        usuario = usuario_de_claims(decodificar(token.strip()))
    except jwt.ExpiredSignatureError as e:
        raise _no_autenticado("Tu sesión venció. Vuelve a iniciar sesión.") from e
    except (jwt.PyJWTError, KeyError, ValueError) as e:
        log.info("Token rechazado: %s", e)
        raise _no_autenticado("La sesión no es válida. Vuelve a iniciar sesión.") from e
    if usuario is None:
        raise HTTPException(403, "Tu cuenta todavía no tiene un rol asignado. Pide a la administración que te lo asigne.")
    return usuario


def requiere(*roles: str):
    """Dependencia de FastAPI: deja pasar solo a esos roles (y siempre al modo local)."""
    for r in roles:
        assert r in ROLES, r

    def dependencia(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
        if usuario.local or usuario.rol in roles:
            return usuario
        raise HTTPException(
            403, f"Tu rol ({NOMBRE_ROL[usuario.rol]}) no puede hacer esto.")

    return dependencia


# ------------------------------------------------------------- alcance de datos
def puede_ver_lote(usuario: Usuario, es_demo: bool, usuario_id: str | None) -> bool:
    """Reglas por fila de la API (las mismas que las políticas RLS de la migración 0003)."""
    if usuario.local:
        return True
    if es_demo != usuario.demo:
        return False
    if usuario.rol == "enologa" and not usuario.demo:  # el espacio DEMO es compartido
        return usuario_id == usuario.id
    return True


def quien(usuario: Usuario, texto_del_cuerpo: str = "") -> str:
    """Nombre que se guarda en `capturado_por`, `quien`, `catador`…: el de la cuenta; solo en modo
    local se acepta el texto de la petición."""
    return texto_del_cuerpo if usuario.local else usuario.etiqueta
