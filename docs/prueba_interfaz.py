"""Prueba de interfaz de VinoScore con Playwright (Chromium).

Uso (con la API corriendo y la web compilada):

    python docs/prueba_interfaz.py http://localhost:8001            # todas las secciones
    python docs/prueba_interfaz.py http://localhost:8001 --solo tema

Secciones: tema, sergio, enologa, cata, trazabilidad. La sección "sergio" cambia la regla activa y guarda
decisiones en la base de la API a la que apunta: úsala con una base de pruebas, nunca
con la de la bodega. Al terminar deja la regla en 0.5 con costos de 500 y 1,500.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request

from playwright.sync_api import Page, sync_playwright

FALLAS: list[str] = []

BUSCAR = "Buscar lote por nombre o código de trazabilidad"
FORMATO_TRAZ = re.compile(r"^[A-Z]{2,4}-\d{2}-[A-Z]{2,4}-[A-Z0-9]{2,6}-\d{3}$")


def revisar(condicion: bool, mensaje: str) -> None:
    print(("  ok    " if condicion else "  FALLA ") + mensaje)
    if not condicion:
        FALLAS.append(mensaje)


def api(url: str, ruta: str, metodo: str = "GET", cuerpo: dict | None = None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url + ruta, data=datos, method=metodo, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read().decode())


def regla_inicial(url: str) -> None:
    api(url, "/configuracion", "PUT", {
        "umbral_activo": 0.5, "costo_falso_premium": 500, "costo_bueno_perdido": 1500, "actualizado_por": "prueba",
    })


# Elementos visibles con alguna esquina redonda (la regla del dueño: ninguna).
JS_ESQUINAS = """() => [...document.querySelectorAll('body *')].filter(e => {
  const r = e.getBoundingClientRect();
  if (!r.width || !r.height) return false;
  const s = getComputedStyle(e);
  return ['borderTopLeftRadius','borderTopRightRadius','borderBottomLeftRadius','borderBottomRightRadius']
    .some(k => s[k] !== '0px');
}).slice(0, 30).map(e => e.tagName.toLowerCase() + ' ' + String(e.getAttribute('class') || '').slice(0, 70))"""

JS_DESBORDE = "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"

# La tabla de lotes vive en un contenedor con desplazamiento propio: el de la página no basta.
JS_TABLA = """() => { const t = document.querySelector('table[aria-label="Lotes"]');
  if (!t) return null; const w = t.parentElement; return [w.scrollWidth, w.clientWidth]; }"""


def tabla_cabe(pg: Page, donde: str) -> None:
    medida = pg.evaluate(JS_TABLA)
    revisar(medida is not None and medida[0] <= medida[1],
            f"{donde}: la tabla de lotes cabe completa sin desplazarse ({medida})")


def esquinas(pg: Page, donde: str) -> None:
    n = pg.evaluate("document.querySelectorAll('body button, body input').length")
    revisar(n >= 3, f"{donde}: la app cargó ({n} botones y campos)")
    redondas = pg.evaluate(JS_ESQUINAS)
    revisar(not redondas, f"{donde}: ninguna esquina redonda" + ("" if not redondas else f" (hay {len(redondas)}: {redondas[:6]})"))


# ---------------------------------------------------------------------- tema
def seccion_tema(nav, url: str) -> None:
    print("tema")
    ctx = nav.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    errores: list[str] = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.goto(url + "/?rol=sergio")
    pg.wait_for_load_state("networkidle")
    revisar(pg.evaluate("document.documentElement.dataset.tema") == "oscuro", "abre en tema oscuro por defecto")
    revisar(pg.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(20, 21, 22)", "fondo oscuro #141516")
    esquinas(pg, "Sergio")

    pg.get_by_role("button", name="Cambiar a tema claro").click()
    revisar(pg.evaluate("document.documentElement.dataset.tema") == "claro", "el interruptor cambia a claro")
    pg.reload()
    pg.wait_for_load_state("networkidle")
    revisar(pg.evaluate("document.documentElement.dataset.tema") == "claro", "el tema claro se recuerda al recargar")
    revisar(pg.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(247, 247, 245)", "fondo claro #F7F7F5")
    pg.get_by_role("button", name="Cambiar a tema oscuro").click()

    pg.goto(url + "/?rol=enologa")
    pg.wait_for_load_state("networkidle")
    esquinas(pg, "Enóloga")
    revisar(not errores, "sin errores de JavaScript" + (f": {errores}" if errores else ""))
    ctx.close()

    # Con el almacenamiento del navegador bloqueado la app abre igual, en oscuro.
    ctx = nav.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script("Object.defineProperty(window, 'localStorage', { get() { throw new Error('bloqueado'); } });")
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.goto(url + "/?rol=sergio")
    pg.wait_for_load_state("networkidle")
    revisar(pg.evaluate("document.documentElement.dataset.tema") == "oscuro", "sin localStorage abre en oscuro")
    revisar(not errores, "sin localStorage no hay errores" + (f": {errores[:2]}" if errores else ""))
    boton = pg.get_by_role("button", name="Cambiar a tema claro")
    if boton.count():
        boton.click()
        revisar(pg.evaluate("document.documentElement.dataset.tema") == "claro", "sin localStorage el interruptor funciona")
    else:
        revisar(False, "sin localStorage se ve el interruptor de tema")
    ctx.close()


JS_MOVER = (
    "(e, d) => { const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;"
    " s.call(e, String(Number(e.value) + d)); e.dispatchEvent(new Event('input', {bubbles: true})); }"
)


def aparece(loc, ms: int = 5000) -> bool:
    """Espera a que el elemento se vea (las respuestas de la API tardan un poco)."""
    try:
        loc.first.wait_for(state="visible", timeout=ms)
        return True
    except Exception:
        return False


def solo_digitos(t: str) -> str:
    return "".join(c for c in t if c.isdigit())


def codigo_ficha(pg: Page) -> str:
    return pg.get_by_role("region", name="Ficha del lote").locator("h2").first.inner_text()


# -------------------------------------------------------------------- sergio
def seccion_sergio(nav, url: str) -> None:
    print("sergio")
    regla_inicial(url)
    ctx = nav.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    pg.goto(url + "/?rol=sergio")
    pg.wait_for_load_state("networkidle")
    filas = pg.locator("tbody tr[data-codigo]")
    filas.first.wait_for()

    # Todo a la vista sin hacer clic.
    for desc, loc in [
        ("umbral", pg.locator("#umbral")),
        ("costo falso Premium", pg.locator("#costo-fp")),
        ("costo bueno perdido", pg.locator("#costo-fn")),
        ("modo Sello Premium", pg.get_by_role("button", name="Sello Premium")),
        ("gráfica de costo", pg.get_by_role("radiogroup", name="Costo esperado por cada 100 lotes, según el umbral")),
        ("tabla de lotes", pg.get_by_role("table", name="Lotes")),
        ("ficha del lote", pg.get_by_role("region", name="Ficha del lote")),
    ]:
        revisar(loc.count() > 0 and loc.first.is_visible(), f"se ve sin clics: {desc}")
    primero = filas.first.get_attribute("data-codigo")
    pg.get_by_role("region", name="Ficha del lote").locator("h2").first.wait_for()
    revisar(codigo_ficha(pg).startswith(f"Lote {primero}"), f"la ficha abre con el lote más prometedor ({primero})")

    # Contadores que filtran.
    filtros = pg.get_by_role("group", name="Filtrar por semáforo")
    filtros.get_by_role("button", name="Estándar").click()
    sems = set(filas.evaluate_all("rs => rs.map(r => r.dataset.semaforo)"))
    revisar(sems == {"rojo"}, f"el contador Estándar deja solo lotes estándar ({sems})")
    filtros.get_by_role("button", name="Estándar").click()
    revisar(len(set(filas.evaluate_all("rs => rs.map(r => r.dataset.semaforo)"))) > 1, "otro clic quita el filtro")

    # Búsqueda.
    pg.get_by_label(BUSCAR).fill("DEMO-1")
    codigos = filas.evaluate_all("rs => rs.map(r => r.dataset.codigo)")
    revisar(bool(codigos) and all("DEMO-1" in c for c in codigos), "la búsqueda filtra por nombre del lote")
    pg.get_by_label(BUSCAR).fill("")

    # Código de trazabilidad en la tabla y arriba de la ficha; los DEMO quedan como "blanco, añada desconocida".
    trazas = filas.locator("[data-testid=traz]").all_inner_texts()
    revisar(len(trazas) == filas.count() and all(FORMATO_TRAZ.match(t) for t in trazas),
            f"cada fila de la tabla muestra su código de trazabilidad ({trazas[:2]})")
    ficha_sergio = pg.get_by_role("region", name="Ficha del lote")
    arriba = ficha_sergio.locator("[data-testid=codigo-trazabilidad]").first.inner_text()
    revisar(arriba == trazas[0], f"la ficha muestra el código de trazabilidad arriba ({arriba})")
    ident = ficha_sergio.locator("[data-testid=identidad]").inner_text()
    revisar("blanco" in ident and "añada desconocida" in ident and "región: base pública" in ident,
            f"un lote DEMO se identifica como blanco, añada desconocida, base pública ({ident!r})")
    pg.get_by_label(BUSCAR).fill(trazas[1])
    revisar(filas.count() == 1 and filas.first.locator("[data-testid=traz]").inner_text() == trazas[1],
            "la búsqueda también encuentra por código de trazabilidad")
    pg.get_by_label(BUSCAR).fill("")

    # Historia del lote: en orden (un DEMO no trae etapa, así que no tiene evento de proceso; eso se prueba en "trazabilidad").
    historia = ficha_sergio.locator("[data-testid=historia] li")
    aparece(historia)
    tipos = historia.evaluate_all("l => l.map(e => e.dataset.tipo)")
    ORDEN_TIPOS = {"proceso": 0, "analisis": 1, "cata": 2, "almacenamiento": 3, "decision": 4}
    revisar("analisis" in tipos and tipos == sorted(tipos, key=ORDEN_TIPOS.get),
            f"la ficha trae la historia del lote en orden ({tipos})")

    # Etiqueta QR: una imagen vectorial con el código de trazabilidad, y al imprimir solo sale la etiqueta.
    ficha_sergio.get_by_role("button", name="Etiqueta QR").click()
    dialogo = pg.get_by_role("dialog")
    revisar(aparece(dialogo.get_by_role("img", name=re.compile("Código QR"))), "la etiqueta muestra el QR")
    revisar(dialogo.locator("[data-testid=etiqueta-codigo]").inner_text() == arriba, "la etiqueta repite el código en letras")
    modulos = dialogo.locator("svg[role=img] path").get_attribute("d").count("M")
    revisar(modulos > 100, f"el QR trae módulos dibujados ({modulos})")
    revisar(dialogo.locator("[data-testid=etiqueta]").evaluate("e => getComputedStyle(e).backgroundColor") == "rgb(255, 255, 255)",
            "la etiqueta es blanca aun en tema oscuro (se lee con cualquier lector)")
    esquinas(pg, "etiqueta QR")
    pg.emulate_media(media="print")
    imprime = pg.evaluate("""() => {
      const v = (e) => getComputedStyle(e).visibility;
      return [v(document.querySelector('#etiqueta-imprimible')), v(document.querySelector('table')), v(document.querySelector('header'))];
    }""")
    revisar(imprime == ["visible", "hidden", "hidden"], f"al imprimir solo se ve la etiqueta ({imprime})")
    pg.emulate_media(media="screen")
    pg.keyboard.press("Escape")
    revisar(pg.get_by_role("dialog").count() == 0, "Esc cierra la etiqueta")

    # Elegir otra fila cambia la ficha.
    tercero = filas.nth(2).get_attribute("data-codigo")
    filas.nth(2).click()
    pg.wait_for_timeout(500)
    revisar(codigo_ficha(pg).startswith(f"Lote {tercero}"), "clic en otra fila cambia la ficha")
    revisar(filas.nth(2).get_attribute("data-elegido") == "true"
            and filas.nth(2).locator("button").first.get_attribute("aria-current") == "true",
            "la fila elegida queda marcada (y su botón lo anuncia con aria-current)")
    revisar(pg.locator("tbody tr[data-elegido]").count() == 1, "solo una fila queda marcada")

    # Gráfica de la regla: una sola parada de Tab; las flechas cambian el umbral.
    barras = pg.locator("[data-indice]")
    revisar(barras.count() == 19 and pg.locator("[data-indice][tabindex='0']").count() == 1,
            "la gráfica es una sola parada de Tab (19 barras, una enfocable)")
    antes = pg.locator("#umbral").input_value()
    pg.locator("[data-indice][tabindex='0']").focus()
    pg.keyboard.press("ArrowLeft")
    pg.wait_for_timeout(200)
    despues = pg.locator("#umbral").input_value()
    revisar(abs(float(despues) - (float(antes) - 0.05)) < 1e-6, f"flecha izquierda en la gráfica baja el umbral ({antes} a {despues})")
    revisar(pg.evaluate("document.activeElement.getAttribute('aria-checked')") == "true", "el foco sigue a la barra elegida")
    pg.keyboard.press("ArrowRight")
    pg.wait_for_timeout(200)
    revisar(pg.locator("#umbral").input_value() == antes, "flecha derecha regresa al umbral anterior")

    # Simulador.
    # Hacia abajo: los lotes más prometedores suelen tener el alcohol cerca del tope del control.
    pg.locator("#sl-alcohol").evaluate(JS_MOVER, -1.2)
    pg.wait_for_timeout(900)
    cambio = pg.get_by_text(re.compile("La probabilidad (sube|baja)"))
    if not aparece(cambio):
        print("    simulador muestra:", pg.locator("#sim-titulo").locator("xpath=../..").inner_text()[:400].replace("\n", " | "))
    revisar(cambio.count() > 0, "el simulador recalcula")
    texto_ficha = pg.get_by_role("region", name="Ficha del lote").inner_text()
    revisar("Línea clara" not in texto_ficha and "Línea fuerte" in texto_ficha,
            "la leyenda del simulador vale en los dos temas (sin 'Línea clara')")

    # Decisión.
    ficha = pg.get_by_role("region", name="Ficha del lote")
    ficha.get_by_label("Comentario").fill("Probar el viernes")
    ficha.get_by_role("button", name="Mandar a cata").click()
    revisar(aparece(ficha.get_by_text("Listo: el lote quedó como Mandar a cata.")), "la decisión se guarda")
    pg.wait_for_timeout(600)
    fila = pg.locator(f'tbody tr[data-codigo="{tercero}"]')
    revisar("Mandar a cata" in fila.inner_text(), "la tabla muestra la decisión nueva")

    # Umbral con teclado y activar.
    pg.locator("#umbral").focus()
    pg.keyboard.press("ArrowRight")
    revisar(pg.locator("#umbral").input_value() == "0.55", "flecha derecha sube el umbral a 0.55")
    pg.get_by_role("button", name="Activar umbral 0.55").click()
    revisar(aparece(pg.get_by_text("Regla activada: Prometedor desde 0.55")), "se activa la regla 0.55")

    # Costos con separador de miles.
    pg.locator("#costo-fp").fill("1,500")
    pg.wait_for_timeout(900)
    datos = api(url, "/perilla?costo_falso_premium=1500&costo_bueno_perdido=1500")
    fila_055 = next(f for f in datos["filas"] if abs(f["umbral"] - 0.55) < 1e-6)
    esperado = solo_digitos(f"{round(fila_055['costo_por_100_lotes']):,}")
    mostrado = solo_digitos(pg.locator("#costo-esperado").inner_text())
    revisar(mostrado == esperado, f"'1,500' se lee como 1500 (costo {mostrado} vs {esperado})")
    tabla_cabe(pg, "1440 px")

    # Una coma que no separa miles es ambigua: se pide corregir, no se adivina.
    pg.locator("#costo-fp").fill("1,5")
    revisar(aparece(pg.get_by_text("Escribe los dos costos"), 3000), "'1,5' no se lee como 15: pide corregir el costo")
    pg.locator("#costo-fp").fill("1,500")

    # Sin lotes que mostrar.
    pg.get_by_label(BUSCAR).fill("ZZZ")
    revisar(pg.get_by_role("region", name="Ficha del lote").get_by_text("No hay lotes con estos filtros").count() > 0,
            "la ficha dice que no hay lotes con estos filtros")
    esquinas(pg, "Sergio")
    revisar(pg.evaluate(JS_DESBORDE), "sin desplazamiento horizontal a 1440 px")
    ctx.close()

    # Falla de /perilla: lo demás sigue funcionando.
    ctx = nav.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    pg.route("**/perilla**", lambda r: r.fulfill(status=500, body="{}"))
    pg.goto(url + "/?rol=sergio")
    pg.wait_for_load_state("networkidle")
    pg.wait_for_timeout(800)
    revisar(pg.get_by_text("No se pudo calcular la regla.").count() > 0, "si /perilla falla, la banda lo dice")
    filas = pg.locator("tbody tr[data-codigo]")
    segundo = filas.nth(1).get_attribute("data-codigo")
    filas.nth(1).click()
    pg.wait_for_timeout(500)
    revisar(codigo_ficha(pg).startswith(f"Lote {segundo}"), "si /perilla falla, la tabla y la ficha siguen")
    ctx.close()

    # Falla de /configuracion: la banda solo dice eso (sin aviso de costos ni "Calculando…").
    ctx = nav.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    pg.route("**/configuracion", lambda r: r.fulfill(status=500, body="{}"))
    pg.goto(url + "/?rol=sergio")
    pg.wait_for_load_state("networkidle")
    pg.wait_for_timeout(800)
    banda = pg.locator("section[aria-labelledby='regla-titulo']")
    revisar(banda.get_by_text("No se pudo cargar la regla activa.").count() > 0, "si /configuracion falla, la banda lo dice")
    revisar(banda.get_by_text("Escribe los dos costos").count() == 0 and banda.get_by_text("Calculando").count() == 0,
            "si /configuracion falla, no aparece el aviso de costos ni 'Calculando…'")
    revisar(pg.locator("tbody tr[data-codigo]").count() > 0, "si /configuracion falla, la tabla sigue")
    ctx.close()

    # Pantalla angosta: la ficha se abre encima y Esc la cierra.
    ctx = nav.new_context(viewport={"width": 900, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    pg.goto(url + "/?rol=sergio")
    pg.wait_for_load_state("networkidle")
    filas = pg.locator("tbody tr[data-codigo]")
    filas.nth(1).click()
    revisar(pg.get_by_role("dialog").count() == 1, "a 900 px la ficha se abre encima")
    pg.keyboard.press("Escape")
    revisar(pg.get_by_role("dialog").count() == 0, "Esc cierra la ficha")
    revisar(pg.evaluate(JS_DESBORDE), "sin desplazamiento horizontal a 900 px")
    tabla_cabe(pg, "900 px")
    ctx.close()

    # Anchos de laptop y de celular: la tabla cabe completa (columna Decisión a la vista).
    for ancho in (1024, 1100, 1280, 390):
        ctx = nav.new_context(viewport={"width": ancho, "height": 900})
        pg = ctx.new_page()
        pg.set_default_timeout(8000)
        pg.goto(url + "/?rol=sergio")
        pg.wait_for_load_state("networkidle")
        pg.locator("tbody tr[data-codigo]").first.wait_for()
        tabla_cabe(pg, f"{ancho} px")
        ctx.close()

    # Un costo guardado con centavos no se redondea al mostrarlo ni al activar otra regla.
    api(url, "/configuracion", "PUT", {
        "umbral_activo": 0.5, "costo_falso_premium": 1500.5, "costo_bueno_perdido": 1500, "actualizado_por": "prueba",
    })
    ctx = nav.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    pg.goto(url + "/?rol=sergio")
    pg.wait_for_load_state("networkidle")
    pg.locator("#costo-fp").wait_for()
    pg.wait_for_timeout(500)
    valor = pg.locator("#costo-fp").input_value()
    revisar(valor == "1,500.5", f"un costo de 1500.5 se muestra completo ({valor})")
    pg.locator("#umbral").focus()
    pg.keyboard.press("ArrowRight")
    pg.get_by_role("button", name="Activar umbral 0.55").click()
    aparece(pg.get_by_text("Regla activada"))
    guardado = api(url, "/configuracion")["costo_falso_premium"]
    revisar(abs(guardado - 1500.5) < 1e-9, f"activar otra regla no cambia el costo guardado ({guardado})")
    ctx.close()
    regla_inicial(url)


# ------------------------------------------------------------------- enóloga
ORDEN_CAMPOS = [
    "density", "alcohol", "pH", "fixed_acidity", "volatile_acidity", "citric_acid",
    "residual_sugar", "chlorides", "sulphates", "free_sulfur_dioxide", "total_sulfur_dioxide",
]
CODIGO_LARGO = "PRUEBA-CODIGO-MUY-LARGO-123456"  # 30 caracteres


def llenar_analisis(pg: Page, valores: dict, enter_al_final: bool = False, omitir: tuple[str, ...] = ()) -> None:
    for clave in ORDEN_CAMPOS:
        if clave not in omitir:
            pg.locator(f"#{clave}").fill(str(valores[clave]))
    if enter_al_final:
        pg.locator(f"#{ORDEN_CAMPOS[-1]}").press("Enter")


def llenar_identidad(pg: Page, variedad: str = "Malbec", anada: str = "2027", melga: str = "M03", etapa: str = "Fermentación") -> None:
    """El paso de identidad: variedad, añada, melga y etapa (botón grande)."""
    pg.locator("#variedad").fill(variedad)
    pg.locator("#anada").fill(anada)
    pg.locator("#melga").fill(melga)
    pg.get_by_role("radiogroup", name="Etapa").get_by_role("radio", name=etapa, exact=True).click()


def elegir_etapa(pg: Page) -> str | None:
    marcado = pg.get_by_role("radiogroup", name="Etapa").locator("[aria-checked=true]")
    return marcado.inner_text() if marcado.count() else None


def seccion_enologa(nav, url: str) -> None:
    print("enologa")
    regla_inicial(url)
    lote = api(url, "/lotes")[0]
    valores = api(url, f"/lotes/{lote['id']}")["valores"]

    ctx = nav.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    pg.goto(url + "/?rol=enologa")
    pg.wait_for_load_state("networkidle")
    esquinas(pg, "Enóloga, inicio")

    pg.get_by_role("button", name="Capturar lote nuevo").click()
    revisar(pg.evaluate("document.activeElement && document.activeElement.id") == "codigo", "el foco empieza en el código del lote")
    normales = pg.get_by_text(re.compile(r"^Normal: "))
    revisar(normales.count() == len(ORDEN_CAMPOS), f"cada análisis muestra su rango normal ({normales.count()} de {len(ORDEN_CAMPOS)})")

    # La identidad del lote va ANTES de los análisis.
    posiciones = pg.evaluate("""() => ['variedad', 'anada', 'melga', 'etapa', 'density']
      .map(id => document.getElementById(id).getBoundingClientRect().top + scrollY)""")
    revisar(posiciones == sorted(posiciones), f"la identidad (variedad, añada, melga, etapa) está antes de los análisis ({[round(p) for p in posiciones]})")
    revisar(pg.get_by_role("radiogroup", name="Etapa").get_by_role("radio").count() == 6, "la etapa ofrece sus 6 botones grandes")
    revisar(pg.get_by_text("Otros análisis (opcional)").count() == 1, "hay un grupo 'Otros análisis (opcional)'")
    nombres_otros = ["acidez_total", "glucosa_fructosa", "acido_malico", "acido_lactico", "glicerol", "temperatura_muestra"]
    revisar(all(pg.locator(f"#{c}").is_visible() for c in nombres_otros), "los 6 análisis opcionales están a la vista sin clics")
    esquinas(pg, "Enóloga, captura")

    pg.locator("#codigo").fill(CODIGO_LARGO)
    pg.locator("#codigo").press("Enter")
    revisar(pg.evaluate("document.activeElement.id") == "tanque", "Enter en el código pasa al tanque")
    pg.locator("#tanque").press("Enter")
    revisar(pg.evaluate("document.activeElement.id") == "variedad", "Enter en el tanque pasa a la variedad")
    pg.locator("#variedad").fill("Malbec")
    pg.locator("#variedad").press("Enter")
    revisar(pg.evaluate("document.activeElement.id") == "anada", "Enter en la variedad pasa a la añada")
    pg.locator("#anada").fill("2027")
    pg.locator("#anada").press("Enter")
    pg.locator("#melga").fill("M03")
    pg.locator("#melga").press("Enter")
    revisar(pg.evaluate("document.activeElement.getAttribute('role')") == "radio", "Enter en la melga pasa a la etapa")
    pg.keyboard.press("Enter")
    revisar(elegir_etapa(pg) is None and pg.evaluate("document.activeElement.getAttribute('role')") == "radio",
            "Enter sin elegir etapa no elige la primera por su cuenta")
    pg.keyboard.press("ArrowRight")
    revisar(elegir_etapa(pg) == "Fermentación", f"las flechas eligen la etapa ({elegir_etapa(pg)})")
    pg.keyboard.press("Enter")
    revisar(pg.evaluate("document.activeElement.id") == "density", "Enter con etapa elegida pasa al primer análisis")
    pg.locator("#density").fill(str(valores["density"]))
    pg.locator("#density").press("Enter")
    revisar(pg.evaluate("document.activeElement.id") == "alcohol", "Enter en densidad pasa a alcohol")
    revisar(pg.get_by_role("heading", name="Lote nuevo").count() == 1, "Enter a medio formulario no lo envía")

    # Faltan datos de identidad: se señala y no se guarda.
    pg.locator("#variedad").fill("")
    pg.get_by_role("button", name="Guardar y evaluar").click()
    revisar(aparece(pg.get_by_text("Falta este dato.")), "sin variedad no se guarda y se señala el campo")
    revisar(pg.evaluate("document.activeElement.id") == "variedad", "el foco va al primer dato que falta")
    pg.locator("#variedad").fill("Malbec")

    pg.locator("#chlorides").fill("0.25")
    revisar(aparece(pg.get_by_text("Se ve fuera de lo normal")), "avisa si un valor sale de lo normal")

    pg.locator("#acido_malico").fill("1.8")
    llenar_analisis(pg, {**valores, "chlorides": 0.25}, enter_al_final=False)
    pg.locator("#temperatura_muestra").fill("18")
    pg.locator("#temperatura_muestra").press("Enter")
    revisar(aparece(pg.get_by_text(re.compile(r"^\d+ %$")), 8000), "Enter en el último campo guarda y muestra la probabilidad")
    codigo_capturado = pg.get_by_test_id("codigo-trazabilidad").inner_text()
    revisar(codigo_capturado == "TUL-27-MAL-M03-001", f"el resultado muestra el código de trazabilidad ({codigo_capturado})")
    lote_api = next(l for l in api(url, "/lotes") if l["codigo"] == CODIGO_LARGO)
    ficha_api = api(url, f"/lotes/{lote_api['id']}")
    # La melga se escribe en el código (la columna "melga" de la ficha solo se llena si la parcela está registrada).
    revisar(ficha_api["variedad"] == "Malbec" and ficha_api["anada"] == 2027 and "-M03-" in ficha_api["codigo_trazabilidad"]
            and ficha_api["estado"] == "fermentacion"
            and ficha_api["otros"].get("acido_malico") == 1.8 and ficha_api["otros"].get("temperatura_muestra") == 18,
            "se guardaron la identidad (variedad, añada, melga en el código, etapa) y los otros análisis")
    revisar(pg.get_by_text(re.compile("^(Prometedor|Revisar en cata|Estándar)$")).count() > 0, "el resultado dice el semáforo con palabra")
    revisar(pg.get_by_text("Factores principales").count() > 0, "el resultado muestra los factores principales")
    esquinas(pg, "Enóloga, resultado")
    revisar(pg.evaluate(JS_DESBORDE), "resultado sin desplazamiento horizontal a 390 px")

    # El siguiente lote recuerda variedad, añada, melga y etapa del anterior.
    pg.get_by_role("button", name="Capturar otro lote").click()
    revisar(pg.locator("#variedad").input_value() == "Malbec" and pg.locator("#anada").input_value() == "2027"
            and pg.locator("#melga").input_value() == "M03" and elegir_etapa(pg) == "Fermentación",
            "el formulario nuevo recuerda variedad, añada, melga y etapa del lote anterior")

    # Análisis incompleto: se avisa, se pide confirmar y se guarda "Sin evaluación", sin inventar valores.
    pg.locator("#codigo").fill("PRUEBA-INCOMPLETO")
    llenar_analisis(pg, valores, omitir=("density", "alcohol", "pH"))
    revisar(pg.get_by_text("8 de 11 análisis del modelo").count() == 1, "el contador dice cuántos análisis del modelo van (8 de 11)")
    pg.get_by_role("button", name="Guardar y evaluar").click()
    revisar(aparece(pg.get_by_text("Faltan 3 variables del modelo.")), "con variables faltantes se avisa antes de guardar")
    revisar(pg.get_by_role("button", name="Guardar sin evaluar").count() == 1, "el botón pasa a 'Guardar sin evaluar'")
    pg.get_by_role("button", name="Guardar sin evaluar").click()
    revisar(aparece(pg.get_by_text("Sin evaluación: faltan 3 variables del modelo").first), "el resultado dice 'Sin evaluación: faltan 3 variables del modelo'")
    revisar(pg.get_by_text(re.compile("Faltan: .*Densidad")).count() > 0, "el resultado nombra las variables que faltan")
    revisar(pg.get_by_text(re.compile(r"^\d+ %$")).count() == 0, "no se muestra ninguna probabilidad inventada")
    revisar(FORMATO_TRAZ.match(pg.get_by_test_id("codigo-trazabilidad").inner_text()) is not None, "el lote sin evaluar también tiene código de trazabilidad")
    incompleto = next(l for l in api(url, "/lotes") if l["codigo"] == "PRUEBA-INCOMPLETO")
    revisar(incompleto["probabilidad"] is None and incompleto["semaforo"] is None
            and incompleto["mensaje_evaluacion"] == "Sin evaluación: faltan 3 variables del modelo",
            "la API lo guardó sin evaluación")
    esquinas(pg, "Enóloga, sin evaluación")
    pg.get_by_role("button", name="Registrar cata de este lote").click()
    revisar(pg.locator("#codigo").input_value() == "PRUEBA-INCOMPLETO", "'Registrar cata de este lote' llega con el lote ya puesto")
    pg.get_by_role("button", name="Cancelar").click()
    revisar(aparece(pg.get_by_text("Sin evaluación").first), "el inicio lo lista como 'Sin evaluación'")

    # Sin conexión: se guarda en el teléfono y se envía al volver la red.
    pg.get_by_role("button", name="Capturar lote nuevo").click()
    pg.locator("#codigo").fill("PRUEBA-SIN-RED")
    llenar_analisis(pg, valores)
    ctx.set_offline(True)
    pg.get_by_role("button", name="Guardar y evaluar").click()
    revisar(aparece(pg.get_by_text("Guardado en tu teléfono")), "sin red la captura queda en el teléfono")
    pg.get_by_role("button", name="Volver a mis lotes").click()
    revisar(aparece(pg.get_by_text("PRUEBA-SIN-RED")), "el inicio lista la captura pendiente")
    ctx.set_offline(False)
    pg.wait_for_timeout(1500)
    boton = pg.get_by_role("button", name="Enviar ahora")
    if boton.count():
        boton.click()
    pg.wait_for_timeout(2500)
    enviados = [l["codigo"] for l in api(url, "/lotes?orden=fecha")]
    revisar("PRUEBA-SIN-RED" in enviados, "al volver la red la captura se envía")
    try:  # la lista se refresca cuando termina el envío: se espera a que desaparezca
        pg.get_by_text("Esperando conexión para enviarse").first.wait_for(state="hidden", timeout=10000)
        sigue_pendiente = False
    except Exception:
        sigue_pendiente = True
    revisar(not sigue_pendiente, "ya no queda como pendiente")
    revisar(pg.evaluate(JS_DESBORDE), "inicio sin desplazamiento horizontal a 390 px (código de 30 caracteres)")
    ctx.close()

    # El código largo tampoco desborda la tabla de Sergio a 1024 px.
    ctx = nav.new_context(viewport={"width": 1024, "height": 800})
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    pg.goto(url + "/?rol=sergio")
    pg.wait_for_load_state("networkidle")
    pg.get_by_label(BUSCAR).fill("PRUEBA-CODIGO")
    revisar(pg.locator("tbody tr[data-codigo]").count() >= 1, "Sergio ve el lote capturado")
    revisar(pg.evaluate(JS_DESBORDE), "tabla de Sergio sin desplazamiento horizontal a 1024 px")
    tabla_cabe(pg, "1024 px con código de 30 caracteres")
    ctx.close()


def lote_por_api(url: str, codigo: str, completo: bool = True, **identidad) -> dict:
    """Crea un lote con su análisis por la API (para las secciones que no capturan por pantalla)."""
    modelo = api(url, f"/lotes/{api(url, '/lotes')[0]['id']}")["valores"]
    cuerpo = {"codigo": codigo, "capturado_por": "prueba", "variedad": "Malbec", "anada": 2027, "melga": "M03",
              "etapa": "fermentacion", **identidad,
              **({k: v for k, v in modelo.items()} if completo else {k: modelo[k] for k in ORDEN_CAMPOS[3:]})}
    return api(url, "/analisis", "POST", cuerpo)


# ---------------------------------------------------------------------- cata
def seccion_cata(nav, url: str) -> None:
    print("cata")
    regla_inicial(url)
    lote = lote_por_api(url, "PRUEBA-CATA", variedad="Syrah", anada=2026, melga="M07")
    traz = lote["codigo_trazabilidad"]

    ctx = nav.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    errores: list[str] = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.goto(url + "/?rol=enologa")
    pg.wait_for_load_state("networkidle")
    pg.get_by_role("button", name="Registrar cata").click()
    revisar(pg.get_by_role("heading", name="Registrar cata").count() == 1, "'Registrar cata' abre la pantalla de cata")
    atributos = ["color", "limpidez", "aroma", "defectos", "acidez", "dulzor", "tanino", "cuerpo", "persistencia"]
    revisar(all(pg.locator(f"#{a}").is_visible() for a in atributos), "los 9 atributos están a la vista sin clics")
    botones = pg.locator("#aroma [role=radio]")
    revisar(botones.count() == 5 and all(botones.nth(i).bounding_box()["height"] >= 48 for i in range(5)),
            "cada atributo tiene 5 botones grandes (de 48 px o más de alto)")
    revisar(pg.get_by_text(re.compile("1 sin defectos")).count() > 0, "el atributo 'defectos' aclara su escala")
    esquinas(pg, "Cata")

    # Guardar vacío: se señalan los 11 datos que faltan.
    pg.get_by_role("button", name="Guardar cata").click()
    revisar(aparece(pg.get_by_text("Faltan 11 datos")), "una cata vacía dice que faltan 11 datos (lote, 9 atributos y calificación)")
    revisar(pg.evaluate("document.activeElement.id") == "codigo", "el foco va al primer dato que falta")

    # Con teclado: flechas para elegir y Enter para pasar al siguiente atributo.
    pg.locator("#codigo").fill(traz.lower())
    pg.locator("#codigo").press("Enter")
    revisar(pg.evaluate("document.activeElement.getAttribute('role')") == "radio"
            and pg.evaluate("document.activeElement.closest('[role=radiogroup]').id") == "color", "Enter en el lote pasa al primer atributo")
    pg.keyboard.press("ArrowRight")
    pg.keyboard.press("ArrowRight")
    revisar(pg.locator("#color [aria-checked=true]").inner_text() == "3", "dos flechas dejan el color en 3")
    pg.keyboard.press("Enter")
    revisar(pg.evaluate("document.activeElement.closest('[role=radiogroup]').id") == "limpidez", "Enter pasa al siguiente atributo")
    # Con toque: un clic elige y pasa solo al siguiente.
    for a in atributos[1:]:
        pg.locator(f"#{a}").get_by_role("radio", name="4", exact=True).click()
    pg.locator("#global").get_by_role("radio", name="8", exact=True).click()
    revisar(pg.evaluate("document.activeElement.id") == "notas", "al elegir la calificación global el foco pasa a las notas")
    pg.locator("#notas").fill("Frutal, final largo")
    revisar(pg.get_by_text("9 de 9 atributos").count() == 1, "el contador dice 9 de 9 atributos")
    revisar(pg.evaluate(JS_DESBORDE), "la cata no desborda a 390 px")
    pg.locator("#notas").press("Enter")
    revisar(aparece(pg.get_by_text("Cata guardada")), "Enter en las notas guarda la cata")
    catas = api(url, f"/lotes/{lote['lote_id']}/catas")
    revisar(len(catas) == 1 and catas[0]["calificacion_global"] == 8 and catas[0]["atributos"]["color"] == 3
            and catas[0]["atributos"]["persistencia"] == 4 and catas[0]["notas"] == "Frutal, final largo",
            "la API guardó la cata con sus 9 atributos")
    revisar(pg.get_by_text(traz).count() > 0, "la confirmación muestra el código de trazabilidad (se dictó en minúsculas)")

    # Otra cata, ahora por el nombre del lote y sin conexión.
    pg.get_by_role("button", name="Registrar otra cata").click()
    revisar(pg.locator("#codigo").input_value() == "", "la cata nueva empieza vacía")
    pg.locator("#codigo").fill("PRUEBA-CATA")
    for a in atributos:
        pg.locator(f"#{a}").get_by_role("radio", name="2", exact=True).click()
    pg.locator("#global").get_by_role("radio", name="5", exact=True).click()
    ctx.set_offline(True)
    pg.get_by_role("button", name="Guardar cata").click()
    revisar(aparece(pg.get_by_text("Guardado en tu teléfono")), "sin red la cata queda en el teléfono")
    revisar(pg.get_by_text("Cata de PRUEBA-CATA").count() == 0, "(la pantalla de espera no confunde la cata con un análisis)")
    pg.get_by_role("button", name="Volver a mis lotes").click()
    revisar(aparece(pg.get_by_text("Cata de PRUEBA-CATA")), "el inicio lista la cata pendiente")
    ctx.set_offline(False)
    pg.wait_for_timeout(1500)
    boton = pg.get_by_role("button", name="Enviar ahora")
    if boton.count():
        boton.click()
    pg.wait_for_timeout(2500)
    revisar(len(api(url, f"/lotes/{lote['lote_id']}/catas")) == 2, "al volver la red la cata se envía (2 catas en el lote)")
    revisar(not errores, "sin errores de JavaScript" + (f": {errores}" if errores else ""))
    ctx.close()


# -------------------------------------------------------------- trazabilidad
def seccion_trazabilidad(nav, url: str) -> None:
    print("trazabilidad")
    regla_inicial(url)
    ok = lote_por_api(url, "PRUEBA-TRAZ-OK", variedad="Chardonnay", anada=2028, melga="M01")
    sin = lote_por_api(url, "PRUEBA-TRAZ-SIN", completo=False, variedad="Chardonnay", anada=2028, melga="M01")
    revisar(ok["codigo_trazabilidad"] != sin["codigo_trazabilidad"], f"dos lotes con la misma identidad reciben códigos distintos ({ok['codigo_trazabilidad']}, {sin['codigo_trazabilidad']})")
    api(url, "/catas", "POST", {"codigo": ok["codigo_trazabilidad"], "catador": "prueba", "calificacion_global": 7,
                                **{a: 3 for a in ["color", "limpidez", "aroma", "defectos", "acidez", "dulzor", "tanino", "cuerpo", "persistencia"]}})
    todos = [l["codigo_trazabilidad"] for l in api(url, "/lotes")]
    revisar(len(todos) == len(set(todos)), f"ningún código de trazabilidad se repite ({len(todos)} lotes)")
    revisar(all(FORMATO_TRAZ.match(c) for c in todos), "todos los códigos cumplen el formato")

    ctx = nav.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    errores: list[str] = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.goto(url + "/?rol=sergio")
    pg.wait_for_load_state("networkidle")
    pg.get_by_role("combobox", name="Periodo").select_option("todo")
    pg.locator("tbody tr[data-codigo]").first.wait_for()

    filtros = pg.get_by_role("group", name="Filtrar por semáforo")
    filtros.get_by_role("button", name=re.compile("Sin evaluar")).click()
    sems = set(pg.locator("tbody tr[data-codigo]").evaluate_all("rs => rs.map(r => r.dataset.semaforo)"))
    revisar(sems == {""}, f"el filtro 'Sin evaluar' deja solo lotes sin evaluación ({sems})")
    fila = pg.locator('tbody tr[data-codigo="PRUEBA-TRAZ-SIN"]')
    revisar(fila.count() == 1 and "Sin evaluar" in fila.inner_text(), "el lote incompleto aparece en el grupo 'Sin evaluar', sin probabilidad")
    fila.click()
    ficha = pg.get_by_role("region", name="Ficha del lote")
    revisar(aparece(ficha.get_by_text("Sin evaluación: faltan 3 variables del modelo")), "su ficha dice 'Sin evaluación: faltan 3 variables del modelo'")
    revisar(ficha.get_by_role("button", name="Aprobar como Premium").count() == 0, "sin evaluación no hay botones de decisión")
    revisar(ficha.locator("[data-testid=codigo-trazabilidad]").inner_text() == sin["codigo_trazabilidad"], "la ficha sin evaluar muestra su código de trazabilidad")
    revisar("Sin evaluación" in ficha.locator("[data-testid=historia]").inner_text(), "la historia anota el análisis incompleto")
    filtros.get_by_role("button", name="Todos").click()

    # Lote completo: historia con proceso, análisis y cata, en ese orden.
    pg.locator('tbody tr[data-codigo="PRUEBA-TRAZ-OK"]').click()
    pg.wait_for_timeout(500)
    ficha = pg.get_by_role("region", name="Ficha del lote")
    revisar(aparece(ficha.locator("[data-testid=historia] li")), "la ficha muestra la historia del lote")
    tipos = ficha.locator("[data-testid=historia] li").evaluate_all("l => l.map(e => e.dataset.tipo)")
    orden = {"proceso": 0, "analisis": 1, "cata": 2, "almacenamiento": 3, "decision": 4}
    revisar(tipos[:1] == ["proceso"] and "analisis" in tipos and "cata" in tipos,
            f"la historia trae proceso, análisis y cata ({tipos})")
    revisar(ficha.get_by_text("Chardonnay, añada 2028").count() > 0 or "Chardonnay" in ficha.locator("[data-testid=identidad]").inner_text(),
            "la ficha dice la variedad y la añada")
    ficha.get_by_label("Comentario").fill("A reserva")
    ficha.get_by_role("button", name="Estándar").click()
    revisar(aparece(ficha.get_by_text("Listo: el lote quedó como Estándar.")), "se decide un lote evaluado")
    tipos = ficha.locator("[data-testid=historia] li").evaluate_all("l => l.map(e => e.dataset.tipo)")
    revisar(tipos[-1] == "decision", f"la decisión cierra la historia ({tipos})")
    pg.get_by_label(BUSCAR).fill(ok["codigo_trazabilidad"].lower())
    revisar(pg.locator("tbody tr[data-codigo]").count() == 1, "se busca un lote por su código de trazabilidad en minúsculas")
    revisar(not errores, "sin errores de JavaScript" + (f": {errores}" if errores else ""))
    ctx.close()

    # CSV: trae el código de trazabilidad, la identidad y la última cata.
    with urllib.request.urlopen(url + "/exportar.csv") as r:
        texto = r.read().decode("utf-8-sig")
    cabecera = texto.splitlines()[0]
    revisar("Código de trazabilidad" in cabecera and "Variedad" in cabecera and "Aviso de evaluación" in cabecera,
            "el CSV trae código de trazabilidad, variedad y aviso de evaluación")
    revisar(ok["codigo_trazabilidad"] in texto and "Sin evaluación: faltan 3 variables del modelo" in texto, "el CSV lista los lotes con su código y el aviso de los sin evaluar")


SECCIONES = {
    "tema": seccion_tema, "sergio": seccion_sergio, "enologa": seccion_enologa,
    "cata": seccion_cata, "trazabilidad": seccion_trazabilidad,
}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("url", nargs="?", default="http://localhost:8001")
    p.add_argument("--solo", choices=sorted(SECCIONES))
    a = p.parse_args()
    url = a.url.rstrip("/")
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        try:
            for nombre, fn in SECCIONES.items():
                if a.solo in (None, nombre):
                    fn(nav, url)
        finally:
            nav.close()
            try:
                regla_inicial(url)
            except Exception:  # la API puede estar apagada; no oculta las fallas
                pass
    print(f"\n{len(FALLAS)} falla(s)" if FALLAS else "\nTodo bien")
    return 1 if FALLAS else 0


if __name__ == "__main__":
    sys.exit(main())
