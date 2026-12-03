# VinoScore

[![CI](https://github.com/vegarios-spec/vinoscore/actions/workflows/ci.yml/badge.svg)](https://github.com/vegarios-spec/vinoscore/actions/workflows/ci.yml)

**VinoScore estima si un caldo de vino blanco es *prometedor*** (calidad sensorial de 7 o más, en una escala de 0 a 10) a partir de 11 análisis de laboratorio.

Es el prototipo de un proyecto universitario del Tec de Monterrey para un socio formador, **Sergio García**, contador con una finca familiar en San Juan, Argentina, que todavía no produce vino. Lo usan dos personas sobre una sola base de datos:

- **La enóloga** captura los análisis de cada lote desde el celular y ve de inmediato si el lote se ve prometedor.
- **Sergio** decide desde la computadora qué lotes merecen trato premium y ajusta la regla según lo que le cuesta equivocarse.

> ⚠️ **Es un prototipo.** El modelo se entrenó con vinos blancos terminados (tipo Vinho Verde), no con datos de la finca (todavía no hay). Sirve para mostrar cómo funcionaría la herramienta; no debe usarse todavía para decisiones reales. Mira las [limitaciones](#limitaciones).

---

## Pruébalo en línea

> **Estado:** publicada en planes gratuitos (Supabase, Render, Vercel). La API gratuita se duerme tras 15 min sin uso y tarda ~1 min en despertar: abre primero el enlace de salud (ver [`docs/despliegue.md`](docs/despliegue.md)).

| | |
|---|---|
| **Web (Vercel, HTTPS)** | https://vinoscore.vercel.app |
| **API y documentación (Render, HTTPS)** | https://vinoscore-api.onrender.com (`/docs` muestra todos los endpoints; `/salud?base=1` para despertarla) |

**Usuarios de demostración** (la contraseña no está en este repositorio; se entrega aparte al jurado):

| Usuario | Qué puede hacer |
|---|---|
| `demo-enologa@vinoscore.demo` | Capturar lotes, análisis y catas DEMO desde el celular |
| `demo-sergio@vinoscore.demo` | Ver todos los lotes DEMO, decidir y cambiar la regla de decisión |

**Verificado en la URL pública** (2 de diciembre de 2026, con Playwright: [`docs/prueba_publica.py`](docs/prueba_publica.py)): la enóloga demo captura un lote DEMO desde un celular simulado; Sergio demo, desde otro navegador, lo ve y lo aprueba como Premium; la decisión sigue ahí tras recargar y la enóloga no tiene botones de decisión. Capturas en [`docs/capturas/`](docs/capturas/) (`publica_*.png`).

En la pantalla de entrada, el botón **Probar como enóloga** o **Probar como dirección** rellena el correo; solo falta la contraseña. Las cuentas de demostración **solo ven y crean datos DEMO**: lo que pruebes no toca los datos reales ni la regla de decisión de Sergio.

**Para ver que la base es una sola:** entra como enóloga en el celular y captura un lote; en otro navegador entra como dirección: el lote aparece y puedes decidir. [`docs/prueba_publica.py`](docs/prueba_publica.py) lo comprueba solo y toma capturas.

> Si el primer acceso tarda cerca de un minuto, es normal: el plan gratuito de la API se duerme tras 15 minutos sin uso. Ábrela unos minutos antes de presentar ([cómo evitarlo](docs/despliegue.md#que-la-api-no-se-duerma-el-día-de-la-presentación)).

**Roles:** `enologa` (captura y ve sus lotes), `direccion` (ve todo, decide, cambia la regla), `consulta` (solo lectura: familia) y `admin` (gestiona usuarios).

---

## Cómo se ve

VinoScore es una herramienta de trabajo: **todo está a la vista**, sin pestañas ni funciones escondidas.

- **Modo oscuro por defecto**, con un botón en la barra superior para pasar a claro (se recuerda en ese navegador).
- **Sobrio:** grises neutros, esquinas rectas y una sola tipografía (IBM Plex Sans, incluida en la app para que funcione sin conexión). Las cifras van alineadas en columna.
- **El color solo significa datos:** verde, ámbar y rojo marcan el semáforo y siempre van con su palabra (Prometedor, Revisar en cata o Estándar).

### La enóloga (celular)

Inicio con el botón para capturar y sus lotes recientes. La captura va por grupos (lo básico, acidez, azúcar y sulfatos, azufre). Cada campo muestra su **rango normal** y avisa si el valor se sale; **Enter pasa al siguiente campo** y en el último guarda. El resultado muestra la probabilidad, el semáforo y los factores principales.

<table>
  <tr>
    <td align="center"><img src="docs/capturas/enologa-1-inicio.png" width="240" alt="Inicio: botón para capturar y lotes recientes"><br><sub><b>Inicio:</b> capturar y ver sus lotes</sub></td>
    <td align="center"><img src="docs/capturas/enologa-2-captura.png" width="240" alt="Captura con rango normal en cada campo y aviso de valor fuera de lo normal"><br><sub><b>Captura:</b> rango normal y aviso</sub></td>
    <td align="center"><img src="docs/capturas/enologa-3-resultado.png" width="240" alt="Resultado: probabilidad, semáforo y factores"><br><sub><b>Resultado:</b> probabilidad y por qué</sub></td>
  </tr>
</table>

### Sergio (computadora)

Una sola pantalla con tres zonas:

1. **Regla de decisión** (arriba): los dos costos, el umbral con control deslizante y modos rápidos, lo que implica ese umbral, el costo de cada umbral en una gráfica y el botón para activarlo.
2. **Lotes** (izquierda): tabla agrupada por semáforo. Los contadores de colores **son también los filtros**; además hay búsqueda, periodo, tanque y CSV.
3. **Ficha del lote** (derecha): resultado, decisión con comentario, factores principales, simulador, análisis e historial. Abre con el lote más prometedor; en pantallas angostas se abre encima y se cierra con Esc.

![Pantalla de Sergio en modo oscuro](docs/capturas/sergio-1-tablero.png)

| | |
|---|---|
| ![Ficha con el simulador](docs/capturas/sergio-2-ficha.png)<br>**Simulador:** mover alcohol, densidad o cloruros y ver cómo cambiaría la probabilidad | ![Modo claro](docs/capturas/sergio-3-claro.png)<br>**Modo claro:** la misma pantalla |

*Los lotes `DEMO-xx` son datos de demostración: vinos reales del conjunto de pruebas del modelo, no lotes de la finca.*

---

## Cómo correrlo

Se probó en Windows 11 con Python 3.14 y Node.js 26. Necesitas **Python 3.11 o superior** y, para la web, **Node.js 20 o superior**.

### Un solo comando

**Windows (PowerShell):**
```powershell
.\iniciar.ps1
```

**Mac o Linux:**
```bash
./iniciar.sh
```

El script crea el entorno de Python, instala lo necesario, compila la web, carga los 30 lotes de demostración y abre el navegador en <http://localhost:8000>:

| Quién | Dirección |
|---|---|
| Enóloga | <http://localhost:8000> |
| Sergio | <http://localhost:8000/?rol=sergio> (o, desde el menú de perfil de la esquina, "Sergio") |
| Documentación de la API | <http://localhost:8000/docs> |

Si el código de la web cambió desde la última vez (por ejemplo, después de un `git pull`), el script la vuelve a compilar solo e instala las dependencias nuevas.

Opciones: `.\iniciar.ps1 -SinDemo` (sin datos de demostración), `-Puerto 9000`, `-Reconstruir` (compilar la web aunque no haya cambios). En Mac/Linux: `SIN_DEMO=1`, `PUERTO=9000`, `RECONSTRUIR=1`.

### Otras formas

| Forma | Comando | Estado |
|---|---|---|
| Docker | `docker compose up --build` | ⚠️ **Sin probar todavía.** El CI lo prueba en cada push (trabajo `docker`: construye, arranca y consulta `/docs` y `/lotes`), pero **aún no ha corrido**. La máquina de desarrollo no puede usar Docker (virtualización apagada y sin WSL 2). Este aviso se quita cuando el CI pase |
| Make | `make iniciar` (también `make pruebas`, `make web`, `make demo`) | Probado a mano en Windows 11 con GNU Make 4.4.1. En Ubuntu lo prueba el CI (trabajo `iniciar`) pero **aún no ha corrido**; en Mac, sin probar. Ojo: `make limpiar` borra también `vinoscore.db` |
| Modo desarrollo | `uvicorn api.main:app --reload` y, en otra terminal, `cd web && npm run dev` (<http://localhost:5173>) | Probado |

### Probarlo desde el celular

Con el servidor corriendo, abre `http://<IP de tu computadora>:8000` en el celular conectado a la misma red wifi. **Para instalarlo como app (PWA) hace falta HTTPS**; en pruebas locales solo funciona en `localhost`. Con `http://` por la red local la captura y el modo sin conexión funcionan, pero el navegador no ofrece "Instalar". En producción, el hosting da HTTPS automáticamente.

### Pruebas

```bash
.venv/Scripts/python -m pytest api/tests -q     # Windows
.venv/bin/python -m pytest api/tests -q         # Mac / Linux
```

50 pruebas: predicción y semáforo, razones, regla de decisión (costo por umbral), validación de datos y los endpoints. Usan una base de datos temporal, nunca la real.

**Integración continua (CI).** En cada push y pull request, GitHub Actions (`.github/workflows/ci.yml`) corre, sin depender de ninguna computadora en particular:

| Trabajo | Qué prueba |
|---|---|
| `api` | Las 200 pruebas de pytest (Ubuntu, Python 3.12) |
| `web` | `tsc --noEmit` y `npm run build` (Node 20) |
| `docker` | `docker compose up --build`, espera a `/docs` y comprueba que `/lotes` responda 200 |
| `iniciar` | `./iniciar.sh` (Ubuntu y macOS) y `make iniciar` (Ubuntu): la web y `/lotes` deben responder |
| `interfaz` | La prueba de interfaz con Playwright, contra una base de prueba (`prueba.db`, nunca `vinoscore.db`) |
| `accesibilidad` | axe (`@axe-core/playwright`) en las pantallas de la enóloga y de Sergio, en tema oscuro y claro; falla solo con problemas *serious* o *critical* |

Lo que ninguna máquina automática puede revisar (lector de pantalla y teléfono real) está en [`docs/pruebas_manuales.md`](docs/pruebas_manuales.md).

**Prueba de la interfaz** (Playwright, con la API corriendo y la web compilada):

```bash
python docs/prueba_interfaz.py http://localhost:8000            # todo
python docs/prueba_interfaz.py http://localhost:8000 --solo tema # tema | sergio | enologa
```

Revisa el tema oscuro y claro, que no haya esquinas redondas, la regla de decisión, filtros, ficha, simulador, decisiones, la captura con Enter y rangos, el modo sin conexión y que nada desborde a 390 px. **Guarda lotes y decisiones de prueba:** úsala con una base de demostración, nunca con una base que tenga datos reales de la finca.

### Reentrenar el modelo

```bash
python modelo/entrenar.py
```

Reproduce el modelo del equipo y vuelve a escribir `modelo/vinoscore_rf.joblib` y `modelo/metricas.json`. Si las métricas se alejan más de ±0.02 de las del equipo, el script se detiene y no guarda nada.

---

## Cómo funciona

1. La enóloga captura los 11 análisis de un lote.
2. El **modelo** (un Random Forest de 150 árboles) estima la **probabilidad** de que el vino sea de calidad 7 o más.
3. La probabilidad se convierte en un **semáforo**, siempre con texto (no solo color):

| Semáforo | Palabras | Cuándo |
|---|---|---|
| 🟢 Verde | **Prometedor** | probabilidad ≥ umbral activo (empieza en 0.5) |
| 🟡 Amarillo | **Revisar en cata** | entre 0.3 y el umbral activo |
| 🔴 Rojo | **Estándar** | menos de 0.3 |

4. Se muestran **3 razones** en lenguaje simple, por ejemplo: *"Alcohol alto (12.6 %): favorece la calidad"*.
5. Sergio ve todos los lotes, decide (**Premium**, **Mandar a cata** o **Estándar**) y puede cambiar el umbral en la regla de decisión.

> **Sobre las razones:** son una explicación **aproximada**. Se eligen las 3 variables con más peso en las que el lote más se aleja de la mediana de los vinos buenos, y se dice si ese valor favorece o resta. No es un desglose exacto de lo que calculó el modelo.

### La regla de decisión (antes "perilla del dinero")

Sergio escribe dos costos, en pesos por lote (acepta separador de miles: `1,500`):

- ¿Cuánto le cuesta etiquetar Premium un vino que no lo es? (**falso Premium**)
- ¿Cuánto pierde si un vino bueno se vende como estándar? (**bueno perdido**)

Con eso, VinoScore calcula el costo esperado de cada umbral (de 0.05 a 0.95) y recomienda el más barato:

```
costo = (falsos Premium × costo de un falso Premium) + (buenos perdidos × costo de un bueno perdido)
```

Se calcula con los 1,188 vinos de prueba del modelo y se muestra por cada 100 lotes. También incluye dos modos rápidos: **Sello Premium** (umbral 0.6) y **Filtro a cata** (umbral 0.3). Los costos iniciales ($500 y $1,500) son **de ejemplo**.

---

## Qué tan bien funciona el modelo

El modelo se evaluó con 1,188 vinos que no vio al entrenar (247 de ellos buenos). Esto significa para el negocio:

| Medida | Resultado | Qué significa para tu lote |
|---|---|---|
| **Aciertos** (accuracy) | 83 % | De cada 100 lotes, el modelo clasifica bien unos 83. Ojo: como solo 21 de cada 100 vinos son buenos, decir "estándar" siempre acertaría 79. El modelo mejora eso, pero no tanto como parece. |
| **Precisión** | 65 % | De cada 100 lotes marcados *Prometedor*, unos 65 sí son buenos y 35 no (falsos Premium). |
| **Recall** (cobertura) | 38 % con el umbral 0.5 | De cada 100 vinos buenos, el modelo marca *Prometedor* a unos 38. El resto se va como estándar o amarillo. |
| **AUC** | 0.84 | Si tomas un vino bueno y uno que no lo es, el bueno recibe una probabilidad más alta 84 de cada 100 veces. |

**El umbral cambia el trato entre aciertos y vinos perdidos** (con los 1,188 vinos de prueba):

| Regla | Lotes marcados | De cada 100 marcados, sí son buenos | De cada 100 buenos, los encuentra |
|---|---|---|---|
| **Filtro a cata** (≥ 0.30) | 30 de cada 100 | 50 | 72 |
| Regla inicial (≥ 0.50) | 13 de cada 100 | 65 | 40 |
| **Sello Premium** (≥ 0.60) | 7 de cada 100 | 68 | 24 |

Las variables que más pesan en el modelo son **alcohol** (17 %), **densidad** (12 %) y **cloruros** (9 %), por eso el simulador deja moverlas.

<details>
<summary>Cifras técnicas y diferencia con las del equipo</summary>

Con la receta del equipo (`good = quality ≥ 7`, 11 variables sin escalar, `train_test_split(test_size=0.3, stratify=y, random_state=42)`, `RandomForestClassifier(n_estimators=150, random_state=42)`) el resultado es:

| Métrica (prueba, umbral 0.5) | Este repositorio | Equipo |
|---|---|---|
| Accuracy | 0.827 | 0.831 |
| Precisión (bueno) | 0.646 | 0.655 |
| Recall (bueno) | 0.377 | 0.393 |
| F1 | 0.476 | 0.491 |
| AUC | 0.843 | 0.846 |

La diferencia es de unos 4 vinos de 247 y cae dentro del ruido normal de un Random Forest: con otras 10 semillas, el recall va de 0.377 a 0.401. Lo más probable es que venga de la versión de scikit-learn (aquí, la 1.9.1). Se usan las cifras de este repositorio.

En la tabla de umbrales, el umbral 0.50 da precisión 0.653 y recall 0.397, un poco distinto de lo anterior: allí se aplica la misma regla que el semáforo (probabilidad *mayor o igual* al umbral), y 5 vinos tienen exactamente 0.50, mientras que `predict()` los clasifica como no buenos.
</details>

---

## Estructura del proyecto

```
vinoscore/
├─ data/vino_limpio.csv         3,960 vinos blancos limpios
├─ modelo/
│  ├─ entrenar.py               entrena y verifica el modelo
│  ├─ vinoscore_rf.joblib       modelo entrenado (7.6 MB)
│  └─ metricas.json             métricas, umbrales, rangos normales y medianas
├─ api/                         FastAPI + SQLAlchemy (SQLite)
│  ├─ main.py                   endpoints
│  ├─ servicio_modelo.py        probabilidad, semáforo, razones y avisos
│  ├─ perilla.py                costo esperado por umbral
│  ├─ sembrar_demo.py           lotes DEMO-01…DEMO-30
│  └─ tests/                    pruebas con pytest
├─ web/                         React + Vite + TypeScript + Tailwind (PWA)
├─ docs/                        arquitectura, flujo de usuarios y ruta a producción
├─ iniciar.ps1 / iniciar.sh     un solo comando
└─ Dockerfile, docker-compose.yml, Makefile
```

### Endpoints principales

| Método | Ruta | Para qué |
|---|---|---|
| `POST` | `/analisis` | Guarda el análisis (crea el lote con su código de trazabilidad si es nuevo). Con las 11 variables del modelo corre el modelo y devuelve probabilidad, semáforo y 3 razones; si faltan, lo guarda «sin evaluación» |
| `POST` | `/catas` | Registra la cata de un lote (9 atributos de 1 a 5 y calificación global de 0 a 10) |
| `GET` | `/lotes/trazabilidad/{codigo}` | Busca un lote por su código de trazabilidad (el del QR) |
| `POST` | `/lotes/{id}/eventos`, `/lotes/{id}/almacenamiento` | Etapas del proceso y condiciones de guarda (todavía sin pantalla) |
| `GET` | `/catalogos` | Listas para armar las pantallas: etapas, atributos de cata, otros análisis, variedades |
| `GET` | `/lotes` | Lista los lotes por probabilidad (filtros: `desde`, `hasta`, `tanque`, `semaforo`) |
| `GET` | `/lotes/{id}` | Ficha del lote, con su historia (proceso, análisis, catas, decisiones) |
| `POST` | `/decisiones` | Premium / Mandar a cata / Estándar, con comentario |
| `GET` `PUT` | `/configuracion` | Umbral activo y los dos costos |
| `GET` | `/perilla` | Costo esperado por umbral y recomendación |
| `POST` | `/simular` | Nueva probabilidad con valores modificados, sin guardar nada |
| `GET` | `/exportar.csv` | Lotes y decisiones para Excel |

Si un valor queda fuera del rango normal (percentiles 1 y 99 de los datos), se **guarda de todos modos** y se manda una advertencia. La documentación completa está en `/docs`.

### Base de datos y migraciones

El esquema se versiona con **Alembic** (`alembic/versions/`): `0001` es el esquema anterior, `0002` agrega el modelo de datos ampliado y el código de trazabilidad, y `0003` agrega el usuario que creó cada registro y las reglas por fila (RLS) de PostgreSQL. La API aplica las migraciones pendientes al arrancar; también se pueden correr a mano con `alembic upgrade head`. Una base creada antes de Alembic se reconoce y se actualiza sin perder datos. Estructura completa y diagrama entidad-relación: [`docs/modelo_datos.md`](docs/modelo_datos.md).

### Pasar a PostgreSQL

El controlador (`psycopg`) ya viene en `requirements.txt`. Basta con definir la variable de entorno; la cadena que da Supabase (`postgresql://…`) se acepta tal cual:

```
DATABASE_URL=postgresql://postgres.<referencia>:<clave>@aws-0-<región>.pooler.supabase.com:5432/postgres
```

Todo el proceso (Supabase, Render, Vercel, variables y respaldos): [`docs/despliegue.md`](docs/despliegue.md).

### Inicio de sesión y roles

Con `SUPABASE_URL` definida, la API exige un JWT de Supabase Auth en cada petición, aplica los permisos por rol y toma `capturado_por`, `quien` y `catador` de la cuenta. **Sin** `SUPABASE_URL` (computadora local) todo funciona abierto, como antes; con `ENTORNO=produccion` la API se niega a arrancar sin inicio de sesión. Las cuentas se crean con `python -m api.crear_usuario` o, ya dentro de la web, desde *Administrar usuarios*.

## Documentación

- [`docs/arquitectura.md`](docs/arquitectura.md): diagrama de la arquitectura del prototipo y de la versión objetivo.
- [`docs/contexto_sergio.md`](docs/contexto_sergio.md): lo que dijo Sergio en sus dos videos (su finca, qué pidió y qué hay que registrar). Léelo primero.
- [`docs/modelo_datos.md`](docs/modelo_datos.md): todo lo que guarda la base de datos (diagrama entidad-relación), el código de trazabilidad y las migraciones.
- [`docs/flujo_usuarios.md`](docs/flujo_usuarios.md): qué hacen la enóloga y Sergio, paso a paso, y el recorrido de un lote de la vendimia a la decisión.
- [`docs/despliegue.md`](docs/despliegue.md): cómo publicar en la nube (Supabase, Render, Vercel), qué variable va en qué panel, respaldos y límites de los planes gratuitos.
- [`docs/ruta_a_produccion.md`](docs/ruta_a_produccion.md): qué falta para una aplicación completa y qué hay que conseguir.
- [`docs/pruebas_manuales.md`](docs/pruebas_manuales.md): guías para probar con lector de pantalla (NVDA y TalkBack) y con un teléfono real.
- [`docs/pendientes.md`](docs/pendientes.md): lo que falta hacer y lo que falta saber.

---

## Limitaciones

Lee esto antes de confiar en un resultado:

- **El modelo no conoce la finca.** Se entrenó con vino blanco *terminado* tipo Vinho Verde. Falta validarlo con **caldos en proceso** y, cuando haya datos propios de la finca, con esos datos; podría equivocarse mucho con otras uvas, regiones o etapas.
- **Los análisis de la finca pueden no coincidir.** Si el laboratorio no mide alguna de las 11 variables, o las mide con otro método o unidades, hay que reentrenar.
- **Encuentra pocos vinos buenos con la regla inicial** (recall de 38 %). Para no perder candidatos conviene el modo *Filtro a cata*, a costa de catar más.
- **Las probabilidades no están calibradas.** "71 de cada 100" es una estimación del modelo; no se ha comprobado que 71 de cada 100 lotes así resulten buenos en la realidad.
- **Las razones son aproximadas** (ver arriba).
- **La regla de decisión usa los vinos de prueba del modelo**, donde 21 de cada 100 son buenos. En la finca esa proporción puede ser distinta, y entonces el umbral óptimo también.
- **Es un prototipo:** no hay inicio de sesión (el rol se elige con un botón), la base de datos es un archivo SQLite de un solo usuario, y el modo sin conexión es básico (guarda y reenvía capturas; no guarda las fichas para consultarlas sin red).
- **"Calidad ≥ 7" es el criterio del equipo**, no necesariamente el de Sergio.
- El **orden de captura** de los análisis es una propuesta, por confirmar con la enóloga.

## Créditos

Proyecto del Tec de Monterrey para el socio formador **Sergio García**.

| Integrante | Aportó |
|---|---|
| **Elias Vega Rios** | Modelo de datos |
| **Francisco Romero de la Parra** | Arquitectura y gestión |
| **Diego García Serrano** | UX/UI y comunicación |

Datos: vino blanco tipo Vinho Verde, limpiado por el equipo (`data/vino_limpio.csv`). Parece provenir del conjunto público *Wine Quality* del repositorio UCI; confirmar la fuente antes de citarla.
