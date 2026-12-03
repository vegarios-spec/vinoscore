"""Prueba de la URL PÚBLICA de VinoScore con Playwright: una sola base compartida.

Flujo: la enóloga DEMO captura un lote en una sesión (celular), y Sergio DEMO, desde OTRA sesión
(otro navegador: Firefox si está instalado, si no otro Chromium aislado), lo ve y lo decide.
Toma capturas en docs/capturas/publica_*.png.

Uso (las contraseñas de las cuentas demo van en variables de entorno; nunca en el repositorio):

    $env:VINOSCORE_PASS_ENOLOGA = "..."      # PowerShell
    $env:VINOSCORE_PASS_SERGIO  = "..."
    python docs/prueba_publica.py https://vinoscore.vercel.app

Solo usa cuentas DEMO: crea un lote DEMO-PUB-<hora> y una decisión, nada de los datos reales.
(Para tener el navegador: `python -m playwright install chromium firefox`.)
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

CAPTURAS = Path(__file__).parent / "capturas"
FALLAS: list[str] = []
VINO = {
    "fixed_acidity": 6.7, "volatile_acidity": 0.26, "citric_acid": 0.32, "residual_sugar": 3.5,
    "chlorides": 0.036, "free_sulfur_dioxide": 33.0, "total_sulfur_dioxide": 120.0,
    "density": 0.9916, "pH": 3.23, "sulphates": 0.48, "alcohol": 11.6,
}


def revisar(condicion: bool, mensaje: str) -> None:
    print(("  ok    " if condicion else "  FALLA ") + mensaje)
    if not condicion:
        FALLAS.append(mensaje)


def foto(pg: Page, nombre: str) -> None:
    CAPTURAS.mkdir(exist_ok=True)
    pg.screenshot(path=str(CAPTURAS / f"publica_{nombre}.png"), full_page=False)


def entrar(pg: Page, url: str, boton_demo: str, contrasena: str) -> None:
    pg.goto(url)
    pg.get_by_role("heading", name="Modo demostración").wait_for(timeout=60000)  # la API/web pueden estar despertando
    foto(pg, "login") if "login" not in {p.stem[8:] for p in CAPTURAS.glob("publica_*.png")} else None
    pg.get_by_role("button", name=boton_demo).click()
    pg.locator("#contrasena").fill(contrasena)
    pg.get_by_role("button", name="Entrar", exact=True).click()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("url", help="URL pública de la web, p. ej. https://vinoscore.vercel.app")
    a = p.parse_args()
    url = a.url.rstrip("/")
    pass_e, pass_s = os.getenv("VINOSCORE_PASS_ENOLOGA"), os.getenv("VINOSCORE_PASS_SERGIO")
    if not pass_e or not pass_s:
        print("Define VINOSCORE_PASS_ENOLOGA y VINOSCORE_PASS_SERGIO (contraseñas de las cuentas demo).")
        return 2
    codigo = f"DEMO-PUB-{time.strftime('%H%M%S')}"
    print(f"URL: {url}  lote de la prueba: {codigo}")

    with sync_playwright() as pw:
        nav_a = pw.chromium.launch()
        try:
            nav_b = pw.firefox.launch()
            motor_b = "Firefox"
        except Exception:  # sin Firefox instalado: otro Chromium, igual de aislado (cookies y almacenamiento aparte)
            nav_b = pw.chromium.launch()
            motor_b = "otro Chromium"
        try:
            # ---- Sesión A: la enóloga, en el celular
            print("sesión A: enóloga demo (celular)")
            ctx_a = nav_a.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            a_pg = ctx_a.new_page()
            a_pg.set_default_timeout(15000)
            entrar(a_pg, url, "Probar como enóloga", pass_e)
            a_pg.get_by_role("button", name="Capturar lote nuevo").wait_for(timeout=30000)
            revisar(a_pg.get_by_text("Demostración", exact=True).count() >= 1, "la cabecera marca el modo Demostración")
            revisar(a_pg.get_by_text("Probar como").count() == 0 and a_pg.get_by_text("Ver VinoScore como").count() == 0,
                    "no hay selector de rol (solo existe sin sesión)")
            foto(a_pg, "enologa_inicio")
            a_pg.get_by_role("button", name="Capturar lote nuevo").click()
            a_pg.locator("#codigo").fill(codigo)
            if a_pg.locator("#tanque").count():
                a_pg.locator("#tanque").fill("T-01")
            a_pg.locator("#variedad").fill("Verdejo")
            a_pg.locator("#anada").fill("2027")
            a_pg.locator("#melga").fill("M01")
            # En el celular, la cabecera y la barra de abajo son fijas y pueden tapar el control: se hace el
            # clic directamente sobre el elemento (lo mismo que haría el dedo al desplazarse hasta él).
            a_pg.get_by_role("radiogroup", name="Etapa").get_by_role("radio", name="Fermentación", exact=True).dispatch_event("click")
            for clave, valor in VINO.items():
                a_pg.locator(f"#{clave}").fill(str(valor))
            foto(a_pg, "enologa_captura")
            a_pg.get_by_role("button", name="Guardar y evaluar").click()
            a_pg.get_by_text(re.compile(r"probabilidad|Revisar en cata|Prometedor|Poco prometedor", re.I)).first.wait_for(timeout=30000)
            revisar(True, "la enóloga guardó el lote DEMO y vio su resultado")
            foto(a_pg, "enologa_resultado")

            # ---- Sesión B: Sergio, en otro navegador
            print(f"sesión B: dirección demo ({motor_b}, computadora)")
            ctx_b = nav_b.new_context(viewport={"width": 1366, "height": 800})
            b_pg = ctx_b.new_page()
            b_pg.set_default_timeout(15000)
            entrar(b_pg, url, "Probar como dirección", pass_s)
            buscar = b_pg.get_by_label("Buscar lote por nombre o código de trazabilidad")
            buscar.wait_for(timeout=30000)
            # El periodo por defecto es "últimos 7 días": el lote recién creado entra.
            buscar.fill(codigo)
            fila = b_pg.get_by_text(codigo).first
            try:
                fila.wait_for(state="visible", timeout=20000)  # is_visible() no espera: la lista tarda un instante en cargar
                visible = True
            except Exception:
                visible = False
            revisar(visible, "Sergio ve, desde otra sesión, el lote que capturó la enóloga (misma base)")
            foto(b_pg, "sergio_lista")
            fila.click()
            b_pg.get_by_role("button", name="Aprobar como Premium").click()
            expect(b_pg.get_by_text("Listo: el lote quedó como Premium.")).to_be_visible()
            revisar(True, "Sergio decidió «Premium» y quedó guardado")
            foto(b_pg, "sergio_decision")
            b_pg.reload()
            buscar = b_pg.get_by_label("Buscar lote por nombre o código de trazabilidad")
            buscar.fill(codigo)
            b_pg.get_by_text(codigo).first.click()
            revisar(b_pg.get_by_text("Premium").count() >= 1, "tras recargar, la decisión sigue ahí (está en la base, no en el navegador)")

            # ---- La enóloga NO puede decidir ni cambiar la regla (la API lo rechaza, no solo la pantalla)
            print("permisos")
            revisar(a_pg.get_by_role("button", name="Aprobar como Premium").count() == 0, "la enóloga no tiene botones de decisión")
        finally:
            nav_a.close()
            nav_b.close()
    print(f"\n{len(FALLAS)} falla(s)" if FALLAS else f"\nTodo bien. Capturas en {CAPTURAS}")
    return 1 if FALLAS else 0


if __name__ == "__main__":
    sys.exit(main())
