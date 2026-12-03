"""Crea (o actualiza) una cuenta de VinoScore en Supabase Auth desde tu computadora.

Sirve para dar de alta al PRIMER administrador y a las cuentas de demostración. Después, el
administrador crea a los demás desde la propia web (menú de la cuenta > Administrar usuarios).

Uso (desde la raíz del proyecto, con SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY en el archivo .env):
    python -m api.crear_usuario --correo tu@correo.com --nombre "Tu Nombre" --rol admin
    python -m api.crear_usuario --correo demo-enologa@vinoscore.demo --nombre "Enóloga (demo)" --rol enologa --demo

La contraseña se te pide en la terminal (no se muestra ni se guarda en ningún archivo).
Si la cuenta ya existe, se actualizan su rol y su nombre (y la contraseña, si escribes una).
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys

import httpx

from . import config
from .auth import ROLES
from .usuarios import ClienteSupabase


def main() -> int:
    p = argparse.ArgumentParser(description="Crea una cuenta de VinoScore en Supabase Auth.")
    p.add_argument("--correo", required=True)
    p.add_argument("--nombre", required=True, help="Nombre que saldrá en las capturas y decisiones")
    p.add_argument("--rol", required=True, choices=ROLES)
    p.add_argument("--demo", action="store_true", help="Cuenta de demostración: solo ve y crea datos DEMO")
    p.add_argument("--contrasena-en", metavar="VARIABLE",
                   help="Nombre de una variable de entorno (o del .env) con la contraseña; así no se teclea ni queda en el historial")
    a = p.parse_args()

    if not config.SUPABASE_URL or not config.SUPABASE_SERVICE_ROLE_KEY:
        print("Faltan SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY en el archivo .env.", file=sys.stderr)
        return 1
    if a.contrasena_en:
        contrasena = os.getenv(a.contrasena_en, "")
        if not contrasena:
            print(f"La variable {a.contrasena_en} está vacía o no existe.", file=sys.stderr)
            return 1
    else:
        contrasena = getpass.getpass("Contraseña (mínimo 10 caracteres; Enter para no cambiarla si la cuenta ya existe): ")
    if contrasena and len(contrasena) < 10:
        print("La contraseña debe tener al menos 10 caracteres.", file=sys.stderr)
        return 1
    app_md = {"rol": a.rol, "demo": a.demo, "nombre": a.nombre}

    sb = ClienteSupabase()
    try:
        existente = next((u for u in sb.listar() if (u.get("email") or "").lower() == a.correo.lower()), None)
        if existente:
            cuerpo: dict = {"app_metadata": {**(existente.get("app_metadata") or {}), **app_md}}
            if contrasena:
                cuerpo["password"] = contrasena
            sb.actualizar(existente["id"], cuerpo)
            print(f"Cuenta actualizada: {a.correo} ({a.rol}{', demo' if a.demo else ''}).")
        else:
            if not contrasena:
                print("Una cuenta nueva necesita contraseña.", file=sys.stderr)
                return 1
            sb.crear({"email": a.correo, "password": contrasena, "email_confirm": True, "app_metadata": app_md})
            print(f"Cuenta creada: {a.correo} ({a.rol}{', demo' if a.demo else ''}).")
    except (httpx.HTTPError, Exception) as e:  # noqa: BLE001 - mensaje claro en la terminal
        print(f"No se pudo: {getattr(e, 'detail', e)}", file=sys.stderr)
        return 1
    finally:
        sb.cerrar()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
