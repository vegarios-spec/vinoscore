# Arquitectura de VinoScore

VinoScore tiene tres piezas que se hablan entre sí:

| Pieza | Qué hace | Quién la usa |
|---|---|---|
| **App de la enóloga** | Captura la identidad del lote, sus análisis (los 11 del modelo y otros opcionales) y sus catas; muestra el resultado al instante | La enóloga, desde el celular |
| **Servicio del modelo (API)** | Corre el modelo, calcula el semáforo y las razones, genera el código de trazabilidad de cada lote y guarda todo | Las dos apps |
| **Base de datos** | Guarda lotes (con su código de trazabilidad), análisis, predicciones, catas, historia del proceso, almacenamiento, viñedo, decisiones y la configuración. Su esquema se versiona con migraciones de Alembic ([`modelo_datos.md`](modelo_datos.md)) | La API |
| **Web de Sergio** | Regla de decisión, lotes, ficha con la historia del lote, etiqueta QR imprimible, decisiones y simulador | Sergio, desde la computadora |

Los **cuatro pasos** del flujo son los mismos en las dos versiones:

1. **Guarda:** la enóloga captura el análisis y se guarda en la base de datos.
2. **Pide evaluación:** la app le pide al servicio del modelo que lo evalúe.
3. **Probabilidad y semáforo:** el servicio responde con la probabilidad, el semáforo y las 3 razones.
4. **Consulta y decide:** Sergio ve los lotes y decide: Premium, Mandar a cata o Estándar.

![Arquitectura de VinoScore: prototipo local y versión en la nube](arquitectura.png)

> Versión vectorial: [`arquitectura.svg`](arquitectura.svg). El código fuente del diagrama está en [`diagramas/arquitectura.mmd`](diagramas/arquitectura.mmd).

## Versión del prototipo (lo que existe hoy)

Todo corre en una sola computadora, con una base SQLite. En el prototipo la app hace **un solo envío** (`POST /analisis`) que cubre los pasos 1 y 2: la API guarda el análisis, corre el modelo y devuelve el resultado (paso 3).

```mermaid
flowchart TB
  PE["<b>App de la enóloga</b><br/>web instalable en el celular<br/>captura análisis y catas, guarda sin conexión"]
  PS["<b>Web de Sergio</b><br/>escritorio<br/>historia del lote y etiqueta QR"]
  PA["<b>Servicio del modelo</b><br/>API FastAPI + Random Forest<br/>código de trazabilidad"]
  PD[("<b>Base de datos</b><br/>SQLite local, esquema con Alembic<br/>lotes, análisis, catas, proceso, viñedo")]
  PE -- "<b>1 guarda el análisis</b><br/><b>2 pide evaluación</b><br/>(un solo envío)" --> PA
  PA -- "<b>3 probabilidad,<br/>semáforo y razones</b>" --> PE
  PS -- "<b>4 consulta y decide</b>" --> PA
  PA <-- "guarda y lee" --> PD

  classDef app fill:#ffffff,stroke:#0F7C7A,stroke-width:3px,color:#1B3A57
  classDef api fill:#1B3A57,stroke:#1B3A57,color:#ffffff
  classDef bd fill:#FBF1DD,stroke:#E09F3E,stroke-width:3px,color:#1B3A57
  class PE,PS app
  class PA api
  class PD bd
```

Para pasar a PostgreSQL basta con cambiar la variable `DATABASE_URL`: la API usa SQLAlchemy y no depende de SQLite. Al arrancar, la API aplica las migraciones pendientes (`alembic upgrade head`), así que una base vieja se actualiza sola y sin perder datos. El recorrido completo de un lote, de la vendimia a la decisión, está en [`flujo_usuarios.md`](flujo_usuarios.md).

## Versión en la nube (ya real)

Desde la fase de nube, **la base de datos, el inicio de sesión y el hosting ya son reales**: la web (Vercel) y la API (Render) comparten **una sola base PostgreSQL en Supabase**, con HTTPS y cuentas con rol. La **app móvil nativa** sigue siendo la **fase 2** (hoy la enóloga usa la misma web instalada en el celular, con captura sin conexión).

- **Una sola web para las dos personas.** Según el rol de la cuenta se abre la vista de la enóloga (celular) o la de dirección (computadora); `consulta` es solo lectura y `admin` gestiona usuarios.
- **La API es la puerta única a los datos.** La web nunca habla directo con la base: la API valida el JWT de Supabase en cada petición, aplica los permisos del rol y guarda `capturado_por` y `quien` desde la cuenta (ya no es texto libre).
- **Reglas por fila (RLS) como segunda defensa.** La migración 0003 las activa en todas las tablas: la clave pública de Supabase no puede leer ni escribir nada directo.
- **Datos DEMO aparte.** Las cuentas de demostración solo ven y crean datos DEMO y tienen su propia regla de decisión; lo que pruebe el jurado no toca los datos reales.
- **Cuatro pasos, ahora con sesión:** 1 se inicia sesión; 2 se guarda el análisis y se pide la evaluación (con el JWT); 3 la API responde con la probabilidad, el semáforo y las razones; 4 Sergio consulta y decide.

```mermaid
flowchart TB
  OE["<b>App de la enóloga y web de Sergio</b><br/>una sola web (PWA) en Vercel, con HTTPS<br/>inicio de sesión con rol, captura sin conexión"]
  OU["<b>Cuentas y roles</b><br/>Supabase Auth<br/>enóloga, dirección, consulta y admin"]
  OA["<b>Servicio del modelo</b><br/>API en Render, con HTTPS<br/>valida el JWT y aplica permisos por rol"]
  OD[("<b>Base de datos en la nube</b><br/>PostgreSQL en Supabase, una sola<br/>reglas por fila (RLS), datos DEMO aparte")]
  ON["<b>App móvil nativa</b> (fase 2)<br/>Expo / React Native<br/>sin conexión completo + cámara"]
  OE -- "<b>1 inicia sesión</b>" --> OU
  OE -- "<b>2 guarda el análisis y<br/>pide evaluación</b> (con su JWT)" --> OA
  OA -- "<b>3 probabilidad,<br/>semáforo y razones</b>" --> OE
  OE -- "<b>4 Sergio consulta y decide</b>" --> OA
  OA <-- "guarda y lee" --> OD
  OA -. "valida el JWT" .-> OU
  ON -. "fase 2: usará la misma API" .-> OA

  classDef app fill:#ffffff,stroke:#0F7C7A,stroke-width:3px,color:#1B3A57
  classDef api fill:#1B3A57,stroke:#1B3A57,color:#ffffff
  classDef bd fill:#FBF1DD,stroke:#E09F3E,stroke-width:3px,color:#1B3A57
  classDef aux fill:#F4F6F8,stroke:#9AA9B8,stroke-dasharray:4 3,color:#4A5A6A
  class OE app
  class OA api
  class OD bd
  class ON,OU aux
```

Cómo se publica, qué variable va en qué panel y cómo volver a desplegar: [`despliegue.md`](despliegue.md). Lo que falta para producción real con la bodega (datos de la finca, app nativa, monitoreo) sigue en [`ruta_a_produccion.md`](ruta_a_produccion.md).

## Cómo volver a exportar el diagrama

El diagrama se exporta con [mermaid-cli](https://github.com/mermaid-js/mermaid-cli) (necesita Node.js y un navegador Chromium):

```bash
npx -p @mermaid-js/mermaid-cli mmdc -i docs/diagramas/arquitectura.mmd -o docs/arquitectura.svg -b "#F4F6F8"
npx -p @mermaid-js/mermaid-cli mmdc -i docs/diagramas/arquitectura.mmd -o docs/arquitectura.png -b "#F4F6F8" -s 2
```

Si `mmdc` no encuentra un navegador, instala Chromium o indícale uno con `-p puppeteer-config.json` (un archivo con `{"executablePath": "<ruta a chrome>"}`).
