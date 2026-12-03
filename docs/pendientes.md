# Pendientes

Dos listas: lo que **falta hacer** y lo que **falta saber**. La segunda se contrasta con lo que Sergio dijo en sus videos ([`contexto_sergio.md`](contexto_sergio.md)).

Última revisión: 2026-12-02.

---

## A. Lo que falta hacer

### Pruebas y calidad

1. Probar con un lector de pantalla real (NVDA en Windows y TalkBack en el celular). axe no lo sustituye. **La guía ya está escrita** en [`pruebas_manuales.md`](pruebas_manuales.md); falta hacerla.
2. Probar la app instalada en un celular de verdad: instalarla como app (PWA, requiere HTTPS) y capturar sin conexión. **Guía en `pruebas_manuales.md`** (sección 3); falta la dirección con HTTPS y hacerla.
3. Probar `docker compose up --build`. No se puede en la computadora de desarrollo (virtualización apagada en el BIOS y falta WSL 2), así que lo prueba el CI (trabajo `docker`). **Falta la primera corrida del CI.**
4. Probar `iniciar.sh` y el `Makefile` en Mac o Linux. Lo prueba el CI (`./iniciar.sh` en Ubuntu y macOS; `make iniciar` en Ubuntu). **Falta la primera corrida del CI**; `make` en Mac sigue sin probarse.

### Para que sirva de verdad (producción)

Ninguno está empezado. Están descritos en [`ruta_a_produccion.md`](ruta_a_produccion.md).

5. Base de datos en la nube (PostgreSQL / Supabase). **Las migraciones con Alembic ya existen** (`alembic/`); falta probarlas contra PostgreSQL.
6. Inicio de sesión con roles. Hoy el rol se elige con un botón y cualquiera puede ver todo.
7. Hosting con HTTPS: la API en Render, Railway o Fly.io y la web en Vercel o Netlify.
8. App nativa para la enóloga (Expo / React Native) con modo sin conexión completo y cámara. Hoy es una web instalable (PWA).
9. Reentrenar el modelo con datos propios de la finca (cuando existan) y calibrar las probabilidades. Hoy "71 %" es una estimación, no una frecuencia comprobada.
10. Explicaciones exactas con SHAP, en lugar de los "factores principales" aproximados.
11. Retroalimentación de la cata: **ya se registra** (pantalla «Registrar cata»); falta compararla con lo que predijo el modelo y ver si acertó.
12. Reportes mensuales, monitoreo de errores (Sentry), bitácora de quién cambió qué y aviso de privacidad (LFPDPPP).

### Del modelo de datos ampliado

Lo nuevo (identidad del lote, otros análisis, catas, código de trazabilidad, historia del lote) está en [`modelo_datos.md`](modelo_datos.md). Falta:

- Pantallas para registrar el **proceso** (cambio de etapa, recipiente), el **almacenamiento** y los datos del **viñedo** (parcelas y campañas). La API ya los guarda; hoy se capturan desde `/docs`.
- Los datos nuevos **no entran al modelo**: los 11 análisis siguen siendo los únicos que evalúa.
- Confirmar con la enóloga y Sergio las decisiones de diseño de `modelo_datos.md` (escala de «defectos», cómo se mide la luz, unidades del viñedo).

### Detalles menores

13. El periodo inicial de 7 días oculta los lotes más viejos hasta que lo amplías.
14. 4 avisos de `npm audit` en herramientas que solo se usan al compilar; no se publican. Se dejaron a propósito.

---

## B. Lo que falta saber

**RESUELTO** = ya lo contesta [`contexto_sergio.md`](contexto_sergio.md). **ABIERTO** = falta preguntarlo o decidirlo.

### Datos y modelo

| # | Pregunta | Estado | Respuesta o lo que falta |
|---|---|---|---|
| 1 | ¿De dónde salió el conjunto de datos? | **RESUELTO** | Es una base pública (propiedades fisicoquímicas y calificación de un sommelier), usada como prueba de concepto porque aún no hay datos de la finca (lo dijo el profesor). *Nota:* el nombre exacto de la fuente (parece UCI *Wine Quality*) sigue sin confirmarse; no citarla hasta confirmarlo. |
| 2 | ¿Qué análisis mide de verdad su laboratorio, con qué método y en qué unidades? | **ABIERTO** | Sergio nombró qué quiere registrar (pH, acidez volátil, acidez total, alcohol, glucosa y fructosa, SO₂ libre y total, ácido málico y láctico), pero no método ni unidades. |
| 3 | ¿Hay lotes anteriores con calificación de cata? | **RESUELTO** | **No.** Todavía no hace su primera producción de vino. |
| 4 | ¿Qué considera Sergio "prometedor"? | **ABIERTO** | Hoy es "calidad 7 o más", el criterio del equipo. |
| 5 | ¿Qué tipo de vino y qué etapa? | **RESUELTO** | **Tintos**, y **caldos en proceso**. El modelo se entrenó con blanco terminado: ver la sección 8 de `contexto_sergio.md`. |
| 6 | ¿Qué proporción de sus vinos serán buenos? | **ABIERTO** | La regla de decisión usa 21 de cada 100 (el conjunto de prueba). No hay datos de la finca para cambiarlo. |

### Dinero y regla de decisión

| # | Pregunta | Estado | Respuesta o lo que falta |
|---|---|---|---|
| 7 | ¿Cuánto le cuesta de verdad un falso Premium y cuánto un bueno perdido? | **ABIERTO** | Los $500 y $1,500 son de ejemplo. Son los dos costos. |

### Operación

| # | Pregunta | Estado | Respuesta o lo que falta |
|---|---|---|---|
| 8 | ¿Cómo nombran lotes y tanques? | **ABIERTO** | Sergio dijo que registra el lote, pero no cómo se nombra ni cuántos tanques hay. Mientras tanto cada lote recibe un **código de trazabilidad** (`TUL-27-MAL-M03-001`) con formato configurable; falta que Sergio confirme el formato y las abreviaturas. |
| 9 | ¿Quién captura, en qué dispositivo y con qué conexión? | **ABIERTO** (dispositivo) | Pidió una app móvil o web y dijo que el equipo captura los datos. Falta el dispositivo y si hay conexión en la finca. |
| 10 | ¿En qué orden mide y captura la enóloga? | **ABIERTO** | El orden actual es una propuesta: primero la identidad del lote y luego los análisis. |
| 11 | ¿Qué reportes necesita Sergio, cada cuánto y en qué formato? | **ABIERTO** | Dijo que quiere definir cada cuánto se actualiza el dato; el formato de reportes no. |
| 12 | ¿Qué usuarios y roles habrá? | **RESUELTO** (probables) | Sergio (mete el lote o caldo y ve su estado), su sobrina la enóloga (evalúa lo sensorial) y "el equipo" que captura. En la familia también están su hermano (operaciones), su padre y dos sobrinos geólogos. Falta confirmar quién tendrá cuenta y con qué rol. |

### Proyecto

| # | Pregunta | Estado | Respuesta o lo que falta |
|---|---|---|---|
| 13 | ¿Cuál es el nombre y el logo final? | **ABIERTO** | |
| 14 | ¿Cuál es la fecha de la presentación final? | **ABIERTO** | En `ruta_a_produccion.md` las fechas están como POR CONFIRMAR. |
| 15 | ¿Quién se encarga de hosting, dominio y costos mensuales? | **ABIERTO** | |
| 16 | ¿Qué datos de la finca se pueden publicar? | **ABIERTO** | El repositorio es público. |
