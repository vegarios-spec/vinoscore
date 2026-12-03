"""Gestión de usuarios (solo el rol admin): crear cuentas, cambiar rol, desactivar.

Las cuentas viven en Supabase Auth. Aquí se usa su API de administración con la llave de servicio
(SUPABASE_SERVICE_ROLE_KEY), que existe SOLO en el servidor de la API: nunca en la web ni en el
repositorio. El rol y la marca de demostración se guardan en `app_metadata`, que ningún usuario
puede editar por su cuenta.
"""
from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import auth, config
from .auth import ROLES, Usuario, requiere

router = APIRouter(prefix="/usuarios", tags=["usuarios"])


class UsuarioOut(BaseModel):
    id: str
    correo: str
    nombre: str
    rol: str | None
    demo: bool
    activo: bool
    ultimo_acceso: str | None = None


class UsuarioIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    correo: str = Field(max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    nombre: str = Field(min_length=1, max_length=80)
    rol: str = Field(pattern="^(" + "|".join(ROLES) + ")$")
    demo: bool = False
    contrasena: str = Field(min_length=10, max_length=72, description="Contraseña inicial (mínimo 10 caracteres)")


class UsuarioPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    rol: str | None = Field(default=None, pattern="^(" + "|".join(ROLES) + ")$")
    demo: bool | None = None
    activo: bool | None = None
    contrasena: str | None = Field(default=None, min_length=10, max_length=72)


def _cabeceras_servicio(llave: str) -> dict:
    """Las llaves nuevas (sb_secret_…) no son JWT: solo van en `apikey`. La llave antigua
    service_role sí es un JWT y se manda también como Bearer."""
    if llave.startswith("sb_secret_"):
        return {"apikey": llave}
    return {"apikey": llave, "Authorization": f"Bearer {llave}"}


class ClienteSupabase:
    """Las pocas llamadas de administración que hacen falta. Se puede sustituir en las pruebas."""

    def __init__(self, transporte: httpx.BaseTransport | None = None):
        if not config.SUPABASE_URL or not config.SUPABASE_SERVICE_ROLE_KEY:
            raise HTTPException(
                503, "La administración de usuarios no está configurada en el servidor "
                     "(faltan SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY).")
        self._http = httpx.Client(
            base_url=f"{config.SUPABASE_URL}/auth/v1/admin", timeout=15, transport=transporte,
            headers=_cabeceras_servicio(config.SUPABASE_SERVICE_ROLE_KEY))

    def _llamar(self, metodo: str, ruta: str, **kw) -> dict:
        try:
            r = self._http.request(metodo, ruta, **kw)
        except httpx.HTTPError as e:
            raise HTTPException(502, "No se pudo hablar con el servicio de cuentas. Intenta de nuevo.") from e
        if r.status_code >= 400:
            try:
                detalle = r.json().get("msg") or r.json().get("message") or ""
            except ValueError:
                detalle = ""
            if r.status_code in (400, 409, 422):
                raise HTTPException(422 if r.status_code != 409 else 409, detalle or "Esos datos no son válidos.")
            if r.status_code == 404:
                raise HTTPException(404, "No existe ese usuario.")
            raise HTTPException(502, "El servicio de cuentas respondió con un error.")
        return r.json() if r.content else {}

    def listar(self) -> list[dict]:
        usuarios: list[dict] = []
        for pagina in range(1, 11):
            datos = self._llamar("GET", "/users", params={"page": pagina, "per_page": 100})
            lote = datos.get("users", [])
            usuarios += lote
            if len(lote) < 100:
                break
        return usuarios

    def obtener(self, id_: str) -> dict:
        return self._llamar("GET", f"/users/{id_}")

    def crear(self, cuerpo: dict) -> dict:
        return self._llamar("POST", "/users", json=cuerpo)

    def actualizar(self, id_: str, cuerpo: dict) -> dict:
        return self._llamar("PUT", f"/users/{id_}", json=cuerpo)

    def cerrar(self) -> None:
        self._http.close()


def cliente_supabase():
    c = ClienteSupabase()
    try:
        yield c
    finally:
        c.cerrar()


def _salida(u: dict) -> dict:
    app = u.get("app_metadata") or {}
    meta = u.get("user_metadata") or {}
    correo = u.get("email") or ""
    ban = u.get("banned_until")
    return {
        "id": u["id"], "correo": correo,
        "nombre": str(app.get("nombre") or meta.get("nombre") or correo.split("@")[0]),
        "rol": app.get("rol") if app.get("rol") in ROLES else None,
        "demo": app.get("demo") is True, "activo": not ban,
        "ultimo_acceso": u.get("last_sign_in_at"),
    }


@router.get("", response_model=list[UsuarioOut])
def listar_usuarios(_: Usuario = Depends(requiere(*auth.ADMINISTRAR)), sb=Depends(cliente_supabase)):
    """Todas las cuentas, con su rol (las que aún no tienen rol aparecen con rol vacío)."""
    return sorted((_salida(u) for u in sb.listar()), key=lambda u: u["correo"].lower())


@router.post("", response_model=UsuarioOut, status_code=201)
def crear_usuario(datos: UsuarioIn, _: Usuario = Depends(requiere(*auth.ADMINISTRAR)), sb=Depends(cliente_supabase)):
    """Crea una cuenta ya confirmada, con su rol. La persona puede cambiar su contraseña después."""
    nuevo = sb.crear({
        "email": datos.correo, "password": datos.contrasena, "email_confirm": True,
        "app_metadata": {"rol": datos.rol, "demo": datos.demo, "nombre": datos.nombre},
    })
    return _salida(nuevo)


@router.patch("/{usuario_id}", response_model=UsuarioOut)
def cambiar_usuario(usuario_id: str, datos: UsuarioPatch,
                    yo: Usuario = Depends(requiere(*auth.ADMINISTRAR)), sb=Depends(cliente_supabase)):
    """Cambia nombre, rol, marca de demostración, contraseña o activa/desactiva la cuenta."""
    if usuario_id == yo.id and (
            (datos.rol is not None and datos.rol != "admin") or datos.activo is False):
        raise HTTPException(409, "No puedes quitarte tu propio rol de administración ni desactivar tu cuenta.")
    actual = sb.obtener(usuario_id)
    app = dict(actual.get("app_metadata") or {})
    for campo in ("rol", "demo", "nombre"):
        valor = getattr(datos, campo)
        if valor is not None:
            app[campo] = valor
    cuerpo: dict = {"app_metadata": app}
    if datos.contrasena:
        cuerpo["password"] = datos.contrasena
    if datos.activo is not None:
        cuerpo["ban_duration"] = "none" if datos.activo else "876000h"  # ~100 años
    return _salida(sb.actualizar(usuario_id, cuerpo))
