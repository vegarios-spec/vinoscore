# Flujo de los usuarios

Dos personas usan VinoScore: **la enóloga**, que captura los análisis y las catas de cada lote, y **Sergio**, que decide qué lotes merecen trato premium. Los dos trabajan sobre la misma base de datos.

## El recorrido de un lote

De la vendimia al embotellado, un lote pasa por estas etapas. Cada una deja huella en la **historia del lote** (ficha de Sergio) y todas cuelgan del mismo **código de trazabilidad** (por ejemplo `TUL-27-MAL-M03-001`), que se pega en el tanque con la etiqueta QR.

```mermaid
flowchart LR
  V["<b>1 Vendimia</b><br/>se crea el lote<br/>y recibe su código<br/>de trazabilidad"] --> C["<b>2 Captura</b><br/>identidad + análisis<br/>(enóloga)"]
  C --> EV{"¿Están las 11<br/>variables del<br/>modelo?"}
  EV -- "sí" --> M["<b>3 Evaluación</b><br/>probabilidad, semáforo<br/>y 3 razones"]
  EV -- "no" --> SE["<b>3 Sin evaluación</b><br/>«faltan X variables<br/>del modelo»"]
  SE -. "nuevo análisis<br/>completo" .-> M
  M --> CA["<b>4 Cata</b><br/>9 atributos de 1 a 5<br/>+ calificación global<br/>(enóloga)"]
  CA --> D["<b>5 Decisión</b><br/>Premium, Mandar a cata<br/>o Estándar (Sergio)"]
  D --> EM["<b>6 Embotellado</b><br/>y almacenamiento"]
  EM --> H[("Historia del lote<br/>en la ficha de Sergio")]
  C -.-> H
  CA -.-> H
  D -.-> H
```

Lo que pasa en cada etapa:

| Etapa | Quién | Qué se registra |
|---|---|---|
| 1 Vendimia | Enóloga | Se crea el lote. La API le asigna su código de trazabilidad (valle, añada, variedad, melga y consecutivo) y anota el primer evento del proceso. |
| 2 Captura | Enóloga | Primero la **identidad** del lote (variedad, añada, melga y etapa; se recuerdan del último lote) y después los análisis: los 11 del modelo y, aparte, «Otros análisis (opcional)». |
| 3 Evaluación | API | Si están las 11 variables, corre el modelo (semáforo, probabilidad y razones). Si faltan, el análisis se guarda **sin evaluación** y no se inventa ningún valor. |
| 4 Cata | Enóloga | «Registrar cata»: color, limpidez, aroma, defectos, acidez, dulzor, tanino, cuerpo y persistencia (1 a 5) y una calificación global (0 a 10). Funciona sin conexión. |
| 5 Decisión | Sergio | Premium, Mandar a cata o Estándar, con comentario y la versión del modelo vigente. |
| 6 Embotellado | Enóloga o Sergio | El lote cambia de etapa a *embotellado* (`POST /lotes/{id}/eventos`) y se anotan las condiciones de guarda: temperatura, luz, oxígeno disuelto y cierre (`POST /lotes/{id}/almacenamiento`). **Todavía no hay pantalla para esto**: la API ya lo guarda y la historia del lote lo muestra, pero hoy se registra desde `/docs`. |

El modelo **no cambia**: usa solo las 11 variables con las que se entrenó. Las catas, los otros análisis y los datos del viñedo se guardan para el seguimiento y, más adelante, para reentrenar (ver [`ruta_a_produccion.md`](ruta_a_produccion.md)). La estructura de la base está en [`modelo_datos.md`](modelo_datos.md).

## La enóloga captura un lote (con y sin conexión)

```mermaid
sequenceDiagram
  autonumber
  actor E as Enóloga
  participant A as App (celular)
  participant L as Memoria del celular<br/>(IndexedDB)
  participant S as Servicio del modelo (API)
  participant B as Base de datos

  E->>A: Identidad del lote: código, variedad, añada, melga y etapa (se recuerdan del último lote)
  E->>A: Escribe los análisis (los 11 del modelo y, si quiere, otros opcionales)
  A->>A: Avisa en amarillo si un valor está fuera de lo normal
  E->>A: Toca "Guardar y evaluar" (si faltan variables del modelo, confirma "Guardar sin evaluar")

  alt Hay conexión
    A->>S: POST /analisis (1 guarda + 2 pide evaluación)
    S->>B: Crea el lote si es nuevo (con su código de trazabilidad) y guarda el análisis
    alt Están las 11 variables del modelo
      S->>S: Corre el modelo, calcula semáforo y 3 razones
      S->>B: Guarda la predicción
      S-->>A: 3 probabilidad, semáforo y razones (y avisos de rango)
      A-->>E: Semáforo grande: Prometedor / Revisar en cata / Estándar
    else Faltan variables
      S-->>A: "Sin evaluación: faltan X variables del modelo"
      A-->>E: Dice cuáles faltan y no muestra ninguna probabilidad
    end
    A-->>E: Código de trazabilidad y botón "Etiqueta QR"
  else No hay conexión
    A->>L: Guarda la captura con un identificador único
    A-->>E: "Guardado en el teléfono: se enviará cuando haya red"
    Note over A,L: Cada 20 segundos, y al volver la red, la app reintenta
    A->>S: POST /analisis (mismo identificador)
    S->>B: Guarda (si ya existía, no se duplica)
    S-->>A: Resultado
    A->>L: Borra la captura pendiente
    A-->>E: El lote aparece en el historial con su semáforo
  end
```

## La enóloga registra una cata

```mermaid
sequenceDiagram
  autonumber
  actor E as Enóloga
  participant A as App (celular)
  participant S as Servicio del modelo (API)
  participant B as Base de datos

  E->>A: "Registrar cata" y elige el lote (por su nombre o su código de trazabilidad)
  E->>A: Califica los 9 atributos de 1 a 5 en botones grandes y la calificación global de 0 a 10
  E->>A: Toca "Guardar cata" (Enter pasa al siguiente atributo)
  alt Hay conexión
    A->>S: POST /catas
    S->>B: Guarda la cata en la historia del lote
    S-->>A: Confirmación con el código de trazabilidad
  else No hay conexión
    A->>A: Guarda la cata en el teléfono y la envía cuando vuelve la red (sin duplicarla)
  end
```

## Sergio decide

```mermaid
sequenceDiagram
  autonumber
  actor G as Sergio
  participant W as Web de Sergio
  participant S as Servicio del modelo (API)
  participant B as Base de datos

  G->>W: Abre su pantalla
  W->>S: GET /lotes, GET /configuracion y GET /perilla
  S->>B: Lee lotes, predicciones, decisiones y la regla activa
  S-->>W: Lotes ordenados por probabilidad y costo de cada umbral
  W-->>G: Regla de decisión arriba, tabla de lotes y ficha del lote más prometedor

  G->>W: Elige un lote en la tabla (su ficha aparece a la derecha, y puede buscarlo por nombre o por código de trazabilidad)
  W->>S: GET /lotes/{id}
  S-->>W: Código de trazabilidad, análisis, semáforo, 3 factores principales e historia del lote
  W-->>G: Historia en orden: proceso, análisis, catas, almacenamiento y decisiones

  opt Simulador
    G->>W: Mueve alcohol, densidad o cloruros
    W->>S: POST /simular (no guarda nada)
    S-->>W: Nueva probabilidad
  end

  G->>W: "Aprobar como Premium", "Mandar a cata" o "Estándar" + comentario
  W->>S: POST /decisiones
  S->>B: Guarda la decisión (quién, cuándo y comentario)
  S-->>W: Confirmación
  W-->>G: La decisión queda en el historial del lote

  opt Regla de decisión (siempre a la vista, arriba)
    G->>W: Escribe cuánto cuesta un falso Premium y un bueno perdido y mueve el umbral
    W->>S: GET /perilla (costo esperado por umbral)
    S-->>W: Umbral recomendado y "de cada 100 marcados Premium, X sí lo son"
    G->>W: "Activar el umbral"
    W->>S: PUT /configuracion
    S->>B: Guarda el umbral activo
    Note over G,B: El semáforo de todos los lotes se recalcula con la nueva regla
  end
```

## Qué significa cada color

| Semáforo | Palabras | Regla | Qué hacer |
|---|---|---|---|
| Verde | **Prometedor** | Probabilidad ≥ umbral activo | Buen candidato para el sello Premium |
| Amarillo | **Revisar en cata** | Entre 30 % y el umbral activo | Probarlo en cata antes de decidir |
| Rojo | **Estándar** | Menos de 30 % | Se ve como un vino estándar |

El umbral activo empieza en 0.5 y Sergio lo cambia en la regla de decisión.
