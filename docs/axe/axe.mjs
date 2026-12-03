// Revisión automática de accesibilidad con @axe-core/playwright.
//
// Pantallas: enóloga (inicio, captura, resultado) y Sergio (tablero, ficha),
// en tema oscuro y claro. Falla (código 1) solo si hay problemas "serious" o "critical";
// los "moderate" y "minor" se muestran como avisos.
//
// Uso, con la API corriendo sobre una base de PRUEBA (guarda un lote "AXE-..." por tema):
//   cd docs/axe && npm ci && npx playwright install chromium
//   node axe.mjs http://127.0.0.1:8001
import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";

const URL = (process.argv[2] ?? "http://127.0.0.1:8001").replace(/\/$/, "");
const ETIQUETAS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const GRAVES = new Set(["serious", "critical"]);

const VALORES = {
  density: "0.9940", alcohol: "11.2", pH: "3.2", fixed_acidity: "6.8", volatile_acidity: "0.28",
  citric_acid: "0.33", residual_sugar: "6.0", chlorides: "0.9", sulphates: "0.48",
  free_sulfur_dioxide: "35", total_sulfur_dioxide: "138",
};

const filas = [];
let graves = 0;

async function revisar(page, pantalla, tema, ancho) {
  const r = await new AxeBuilder({ page }).withTags(ETIQUETAS).analyze();
  const g = r.violations.filter((v) => GRAVES.has(v.impact));
  const otros = r.violations.filter((v) => !GRAVES.has(v.impact));
  graves += g.length;
  console.log(
    `  ${pantalla.padEnd(34)} ${tema.padEnd(6)} ${String(ancho).padStart(5)} px  ` +
      `graves ${g.length}  avisos ${otros.length}`,
  );
  for (const v of r.violations) {
    const marca = GRAVES.has(v.impact) ? "FALLA" : "aviso";
    console.log(`    ${marca} [${v.impact}] ${v.id}: ${v.help} (${v.nodes.length} elementos)`);
    for (const n of v.nodes.slice(0, 3)) console.log(`        ${n.target.join(" ")}  ${n.failureSummary?.split("\n")[1] ?? ""}`);
  }
  filas.push({ pantalla, tema, ancho, graves: g.length, avisos: otros.length });
}

async function pagina(nav, tema, ancho, alto = 900) {
  const ctx = await nav.newContext({ viewport: { width: ancho, height: alto } });
  await ctx.addInitScript(
    ([t]) => {
      localStorage.setItem("vinoscore.tema", t);
      localStorage.setItem("vinoscore.nombre", "Prueba axe");
    },
    [tema],
  );
  const page = await ctx.newPage();
  page.setDefaultTimeout(15000);
  return { ctx, page };
}

async function listo(page) {
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(700);
}

const nav = await chromium.launch();
try {
  for (const tema of ["oscuro", "claro"]) {
    // Sergio: tablero (escritorio; la ficha del lote más prometedor ya está a la vista)
    let { ctx, page } = await pagina(nav, tema, 1440);
    await page.goto(`${URL}/?rol=sergio`);
    await listo(page);
    await page.locator("tbody tr[data-codigo]").first().waitFor();
    await revisar(page, "Sergio: tablero", tema, 1440);
    await ctx.close();

    // Sergio: ficha abierta encima (pantalla angosta)
    ({ ctx, page } = await pagina(nav, tema, 900));
    await page.goto(`${URL}/?rol=sergio`);
    await listo(page);
    await page.locator("tbody tr[data-codigo]").nth(1).click();
    await page.waitForTimeout(800);
    await revisar(page, "Sergio: ficha del lote", tema, 900);
    await ctx.close();

    // Enóloga: inicio, captura y resultado (celular)
    ({ ctx, page } = await pagina(nav, tema, 390, 844));
    await page.goto(`${URL}/?rol=enologa`);
    await listo(page);
    await revisar(page, "Enóloga: inicio", tema, 390);

    await page.getByRole("button", { name: "Capturar lote nuevo" }).click();
    await page.waitForTimeout(500);
    await revisar(page, "Enóloga: captura", tema, 390);

    await page.locator("#codigo").fill(`AXE-${tema.toUpperCase()}-${Date.now() % 100000}`);
    for (const [id, valor] of Object.entries(VALORES)) await page.locator(`#${id}`).fill(valor);
    await page.getByRole("button", { name: "Guardar y evaluar" }).click();
    await page.getByText("Factores principales").first().waitFor();
    await page.waitForTimeout(500);
    await revisar(page, "Enóloga: resultado", tema, 390);
    await ctx.close();
  }
} finally {
  await nav.close();
}

console.log(`\n${filas.length} vistas revisadas; problemas serious o critical: ${graves}`);
process.exit(graves ? 1 : 0);
