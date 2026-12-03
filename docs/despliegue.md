# Despliegue en la nube (Supabase + Render + Vercel)

Esta guía deja VinoScore en internet con **HTTPS**, **una sola base de datos compartida** y **inicio de sesión con roles**, con **$0 de licencias** y dentro del tope de **$500 MXN** de hosting (los tres servicios tienen plan gratuito; ver [Límites](#límites-de-los-planes-gratuitos)).

```
Navegador / celular ──► Vercel (la web, HTTPS) ──► Render (la API, HTTPS) ──► Supabase (PostgreSQL + Auth)
                              │                           ▲
                              └── inicia sesión ──────────┘ valida el JWT en cada petición
```

> **Regla de oro:** las variables secretas viven **solo en los paneles** de Render/Vercel/Supabase y, en tu computadora, en el archivo `.env` (que Git ignora). Nunca en el repositorio, nunca en el chat.

## Orden recomendado

1. Supabase (base de datos y cuentas) → 2. Migraciones y primera cuenta → 3. Render (API) → 4. Vercel (web) → 5. Volver a Render con la URL de la web (CORS) → 6. Comprobar.

---

## 1. Supabase: la base de datos y las cuentas

Entra a <https://supabase.com> → **Start your project** (puedes usar tu cuenta de GitHub).

1. **New project** → organización personal.
2. **Name:** `vinoscore`.
3. **Database password:** genera una larga con el botón *Generate*. **Guárdala en tu gestor de contraseñas**: Supabase no la vuelve a mostrar (solo se puede cambiar).
4. **Region:** **East US (North Virginia)**.
   - Es la región gratuita más cercana a México y razonable para Argentina (Sudamérica solo existe como *São Paulo* y no siempre está en el plan gratuito).
   - Elígela igual que la de Render (Virginia) para que la API y la base estén pegadas: cada consulta es más rápida.
5. **Create new project** y espera 1–2 minutos.

### Qué copiar de Supabase (y dónde se pega)

| Dato | Dónde se ve en Supabase | Dónde se pega |
|---|---|---|
| `SUPABASE_URL` (`https://xxxx.supabase.co`) | *Project Settings → Data API → Project URL* | Render, Vercel (como `VITE_SUPABASE_URL`) y tu `.env` |
| Clave **anon / publishable** | *Project Settings → API Keys* | Solo Vercel (`VITE_SUPABASE_ANON_KEY`). Es pública por diseño. |
| Clave **service_role / secret** | *Project Settings → API Keys* | **Solo Render** y tu `.env`. Nunca en Vercel ni en el repo. |
| `DATABASE_URL` (cadena de conexión) | Botón **Connect** (arriba) → **Session pooler** | Render y tu `.env` |
| `SUPABASE_JWT_SECRET` | *Project Settings → JWT Keys* (solo si usa la clave **Legacy HS256**) | Render, solo en ese caso |

**Importante, la cadena de conexión.** En el botón **Connect** hay tres opciones. Usa **Session pooler** (puerto **5432**, usuario `postgres.<referencia>`):

```
postgresql://postgres.<referencia>:<TU_CONTRASEÑA>@aws-0-<región>.pooler.supabase.com:5432/postgres
```

- La conexión *Direct* de Supabase es solo IPv6 y **Render no tiene salida IPv6**: falla con “Network is unreachable”.
- El pooler de *transacción* (puerto 6543) también funciona (la API ya desactiva las sentencias preparadas), pero el de *sesión* es la opción más compatible para las migraciones.
- Si tu contraseña tiene caracteres especiales (`@ : / # ?`), cámbialos por sus códigos (`@` → `%40`) o genera una contraseña solo con letras y números.
- Si pegas `postgresql://…` o `postgres://…`, la API lo convierte sola para el controlador `psycopg`.

### Cuentas: cómo firma Supabase sus tokens

La API acepta los dos esquemas de Supabase: claves **asimétricas** (proyectos nuevos; la API descarga la clave pública de `…/auth/v1/.well-known/jwks.json` y no necesita secreto) y la clave **HS256 antigua** (hace falta `SUPABASE_JWT_SECRET`). Si al iniciar sesión la API contesta “La sesión no es válida”, revisa cuál usa tu proyecto en *JWT Keys*.

### Pasos de seguridad en Supabase

- *Authentication → Sign In / Providers → Email*: **desactiva “Allow new users to sign up”**. Las cuentas las crea la administración (así nadie se registra solo). El enlace mágico seguirá funcionando para cuentas ya creadas.
- *Authentication → URL Configuration*: en **Site URL** y **Redirect URLs** pon la URL de tu web en Vercel (para que el enlace mágico regrese a ella).
- Las tablas ya quedan con **RLS** activado por la migración 0003 (ver más abajo), así que la clave `anon` no puede leer ni escribir nada por la API de datos de Supabase.

---

## 2. Migraciones y la primera cuenta (desde tu computadora)

En la raíz del proyecto, crea tu `.env` (copia `.env.example`) con **solo estas líneas llenas**:

```
DATABASE_URL=postgresql://postgres.<referencia>:<CONTRASEÑA>@aws-0-<región>.pooler.supabase.com:5432/postgres
SUPABASE_URL=https://<referencia>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<la clave service_role>
```

Luego, en una terminal con el entorno virtual activo:

```powershell
pip install -r requirements.txt
alembic upgrade head          # crea las tablas (migraciones 0001, 0002 y 0003) en Supabase
```

Debe terminar sin errores. Al final la tabla `alembic_version` dice `0003_usuarios_y_reglas_por_fila`. (La API también corre las migraciones al arrancar, así que este paso sirve para comprobar la conexión antes de ir a Render.)

> **Aviso:** la migración 0003 (reglas por fila) se probó solo generando su SQL y con las pruebas automáticas; **no se pudo ejecutar contra un PostgreSQL real antes de esta guía**. Si `alembic upgrade head` falla, copia el mensaje completo: es la primera corrida real.

### Crear la primera cuenta de administración

```powershell
python -m api.crear_usuario --correo tu-correo@ejemplo.com --nombre "Tu nombre" --rol admin
```

Te pide la contraseña en la terminal (no se escribe en ningún archivo). Después entras a la web con esa cuenta y creas a las demás desde el menú de tu cuenta → **Administrar usuarios**.

### Cuentas de demostración para el jurado

```powershell
python -m api.crear_usuario --correo demo-enologa@vinoscore.demo --nombre "Enóloga (demo)" --rol enologa --demo
python -m api.crear_usuario --correo demo-sergio@vinoscore.demo  --nombre "Sergio (demo)"  --rol direccion --demo
```

- Elige una contraseña distinta para cada una y **compártela por un medio privado** (nunca en el repositorio, el README ni la presentación impresa).
- Las cuentas `--demo` **solo ven y crean datos DEMO**: lotes aparte, su propia regla de decisión y sin las melgas reales. Nada de lo que prueben el jurado o tú en modo demostración toca los datos reales de Sergio.
- Los 30 lotes DEMO de ejemplo se siembran solos la primera vez que arranca la API (`python -m api.sembrar_demo --solo-si-vacio`).

### Cuentas de la familia

| Persona | Rol | Qué puede hacer |
|---|---|---|
| Sobrina enóloga | `enologa` | Capturar lotes, análisis y catas. Ve **solo sus** lotes. |
| Sergio | `direccion` | Ve todo, decide y cambia la regla de decisión. |
| Hermano, padre, sobrinos geólogos | `consulta` | Solo lectura. |
| Tú / quien administre | `admin` | Ve todo y gestiona usuarios. |

---

## 3. Render: la API

<https://render.com> → regístrate con GitHub → **New → Blueprint** → elige el repositorio y la rama. Render lee `render.yaml` (servicio `vinoscore-api`, plan **Free**, región **Virginia**, construido con el `Dockerfile`).

Cuando te pida las variables marcadas `sync: false`, o después en **Environment**:

| Variable | Valor |
|---|---|
| `DATABASE_URL` | La cadena del **Session pooler** (paso 1) |
| `SUPABASE_URL` | `https://<referencia>.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | La clave **service_role** |
| `SUPABASE_JWT_SECRET` | Solo si el proyecto usa HS256; si no, déjala vacía |
| `CORS_ORIGINS` | La URL de la web en Vercel **sin diagonal final** (se llena en el paso 5; al principio pon `http://localhost:5173`) |
| `ENTORNO` / `AUTH_MODE` | Ya vienen en `render.yaml` (`produccion` / `supabase`) |

`ENTORNO=produccion` es un seguro: si por error falta `SUPABASE_URL`, la API **no arranca** en lugar de quedar abierta sin contraseña.

Cuando termine el despliegue, abre `https://<tu-api>.onrender.com/salud?base=1`: debe responder `{"estado":"ok",…}` (con `base=1` también comprueba la conexión a Supabase). Esa es la URL de la API.

### Que la API no se duerma el día de la presentación

El plan gratuito de Render **duerme el servicio tras 15 minutos sin tráfico** y el primer acceso después tarda cerca de **1 minuto** en despertar. Dos formas de evitarlo:

1. **Sin configurar nada (lo más seguro):** 5–10 minutos antes de presentar, abre `https://<tu-api>.onrender.com/salud?base=1` y espera el `ok`. Después, mientras alguien use la app, no se vuelve a dormir.
2. **Ping programado:** crea un monitor gratuito (por ejemplo en <https://uptimerobot.com> o <https://cron-job.org>) que pida `https://<tu-api>.onrender.com/salud?base=1` **cada 10 minutos**. Úsalo solo los días previos y el día de la presentación: Render desaconseja los pings permanentes y, con 750 horas gratuitas al mes, un servicio despierto 24/7 consume casi todas. `?base=1` además cuenta como actividad para que **Supabase no pause el proyecto** (los gratuitos se pausan tras 7 días sin actividad).

---

## 4. Vercel: la web

<https://vercel.com> → regístrate con GitHub → **Add New → Project** → importa el repositorio.

- **Root Directory:** `web`
- **Framework Preset:** Vite (lo detecta; el `web/vercel.json` ya trae el resto)
- **Environment Variables** (todas las `VITE_*` quedan dentro del código público de la web, por eso **aquí no va ningún secreto**):

| Variable | Valor |
|---|---|
| `VITE_API_URL` | `https://<tu-api>.onrender.com` (sin diagonal final) |
| `VITE_SUPABASE_URL` | `https://<referencia>.supabase.co` |
| `VITE_SUPABASE_ANON_KEY` | La clave **anon / publishable** |
| `VITE_DEMO_ENOLOGA` / `VITE_DEMO_DIRECCION` | (opcional) correos de las cuentas demo si usaste otros |

**Deploy.** Obtienes una URL como `https://vinoscore.vercel.app` con HTTPS. La web es una PWA: en el celular se puede “Agregar a pantalla de inicio” y la enóloga puede capturar sin conexión (se sincroniza al volver la señal).

## 5. CORS: conectar la web con la API

Vuelve a Render → **Environment** → `CORS_ORIGINS` = `https://vinoscore.vercel.app` (tu URL real de Vercel, **sin** diagonal final; si tienes dominio propio, sepáralos con coma) → guarda (Render reinicia la API). Si olvidas este paso, el navegador bloquea las llamadas y la web muestra “No hay conexión con el servidor”.

También pon esa URL en Supabase → *Authentication → URL Configuration* (paso 1).

## 6. Comprobación rápida

1. Abre la URL de Vercel → pantalla de inicio de sesión.
2. Entra con `demo-enologa` → captura un lote DEMO.
3. En **otro navegador** (o ventana privada) entra con `demo-sergio` → el lote aparece y puedes decidir. Es la prueba de “una sola base compartida”.
4. Con una cuenta `consulta`: ves todo, pero no hay botones para decidir ni capturar.

`docs/prueba_publica.py` automatiza los puntos 1–3 con Playwright y toma capturas (ver el encabezado del archivo).

---

## Cómo volver a desplegar

| Qué cambió | Qué hacer |
|---|---|
| **Código de la API** (carpeta `api/`, `modelo/`, `alembic/`) | Haz push a la rama y en Render → **Manual Deploy → Deploy latest commit**. Las migraciones nuevas corren solas al arrancar. |
| **Código de la web** (carpeta `web/`) | Push a la rama: Vercel despliega solo. Para forzarlo: *Deployments → Redeploy*. |
| **Una variable de Render** | Cambiarla en *Environment* reinicia el servicio. |
| **Una variable `VITE_*` de Vercel** | Se aplica en el **siguiente** despliegue: *Deployments → Redeploy* (sin reutilizar el caché de build). |
| **Esquema de la base** | Crea la migración con Alembic, haz push y despliega la API (o corre `alembic upgrade head` desde tu `.env`). |

Para volver a una versión anterior: Render → *Events/Deploys → Rollback*; Vercel → *Deployments → Promote to Production* sobre el despliegue anterior. Las migraciones **no** se revierten solas: si hay que bajar el esquema, hazlo a propósito con `alembic downgrade`.

---

## Respaldos

**El plan gratuito de Supabase no incluye respaldos automáticos** (los respaldos diarios con 7 días de retención son del plan Pro). Por eso:

- **Respaldo manual** (hazlo cada semana y justo antes de presentar), desde tu computadora con el `.env`:
  ```powershell
  python -m api.respaldo
  ```
  Crea `respaldos/AAAA-MM-DD_HHMM/` con un CSV por tabla. Esa carpeta contiene datos reales: guárdala en un lugar privado (ya está en `.gitignore`).
- Si la bodega empieza a depender de la app, lo recomendable es el **plan Pro de Supabase** (≈ 25 USD al mes; fuera del tope de $500 MXN mensuales, así que sería una decisión de Sergio) o respaldos programados con `pg_dump`.

## Límites de los planes gratuitos

Consultados en diciembre de 2026; los planes cambian, **confírmalos en las páginas oficiales antes de presentar**.

| Servicio | Límite que importa | Fuente |
|---|---|---|
| **Supabase Free** | 500 MB de base de datos por proyecto (VinoScore ocupa unos pocos MB); hasta 2 proyectos activos; el proyecto **se pausa tras 7 días sin actividad** (se reactiva desde el panel); **sin respaldos automáticos** | <https://supabase.com/pricing> · <https://supabase.com/docs/guides/platform/backups> |
| **Render Free (web service)** | Se duerme tras **15 min** sin tráfico y tarda ≈ **1 min** en despertar; **750 horas** de instancia al mes; recursos compartidos pequeños; sin disco persistente (por eso la base va en Supabase) | <https://render.com/docs/free> |
| **Vercel Hobby** | Solo **uso personal no comercial**; si se excede el uso gratuito se pausa el proyecto; conserva los últimos despliegues. (La cifra exacta de ancho de banda no la pude confirmar: revísala en la página.) | <https://vercel.com/docs/plans/hobby> |

Costo total: **$0 MXN** al mes con los tres planes gratuitos.

---

## Revisión antes de cada `git push`

Antes de subir, comprueba que no se cuele ningún secreto ni correo personal (el resultado debe salir **vacío**):

```bash
git diff --cached | grep -nEi "eyJ[A-Za-z0-9_-]{20,}\.|service_role|secret|password|passwd|pooler\.supabase\.com|postgres(ql)?(\+psycopg)?://[^ ]*:[^ @]+@|[A-Za-z0-9._%+-]+@(gmail|hotmail|outlook|yahoo)\.com"
git ls-files | grep -E "(^|/)\.env($|\.)" | grep -v "\.env\.example"
```

- La primera línea revisa lo que vas a subir: tokens JWT, claves, contraseñas, cadenas de conexión con clave y correos personales. Aparecerán falsos positivos (la palabra `service_role` o `password` en el código o esta guía): lo que **nunca** debe salir son valores reales.
- La segunda confirma que ningún `.env` está en Git (solo `.env.example`, que lleva los nombres sin valores).
- Los commits usan el correo `noreply` de GitHub, no el personal.
- Si un secreto llegó a subirse: **rótalo** (genera uno nuevo en Supabase/Render), no basta con borrarlo del historial.

## Problemas frecuentes

| Síntoma | Causa probable |
|---|---|
| La web dice “No hay conexión con el servidor” | `CORS_ORIGINS` no coincide con la URL de Vercel (diagonal final, `http` en lugar de `https`) o la API está despertando (espera 1 min) |
| “La sesión no es válida” al entrar | La API no puede validar el token: revisa `SUPABASE_URL` en Render, y si el proyecto usa HS256 pon `SUPABASE_JWT_SECRET` |
| “Tu cuenta todavía no tiene un rol asignado” | La cuenta se creó desde el panel de Supabase sin rol. Asígnalo con `python -m api.crear_usuario` o desde *Administrar usuarios* |
| La API no arranca en Render y dice “abierta a cualquiera” | Falta `SUPABASE_URL` (el seguro de `ENTORNO=produccion` funcionó) |
| `Network is unreachable` al conectar la base | Usaste la conexión *Direct* (IPv6): cambia a **Session pooler** |
| `password authentication failed` | Contraseña de la base mal copiada o con caracteres especiales sin codificar |
| El administrador dice “faltan SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY” | Falta la llave de servicio en Render |
