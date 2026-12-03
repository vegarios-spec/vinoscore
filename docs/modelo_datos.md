# Modelo de datos de VinoScore

Este documento describe **todo lo que guarda la base de datos** y de dónde sale cada dato. Se basa en lo que Sergio pidió registrar ([`contexto_sergio.md`](contexto_sergio.md), sección 5) y mantiene intacto lo que ya funcionaba: los **11 análisis del modelo** y el modelo mismo.

> **El modelo no cambia.** Sigue usando solo las 11 variables con las que se entrenó. Los datos nuevos (ácido málico, cata, viñedo, etc.) se **guardan**, pero todavía **no alimentan** ninguna predicción: sirven para el seguimiento del lote y, cuando haya suficientes catas de la finca, para reentrenar (ver [`ruta_a_produccion.md`](ruta_a_produccion.md)).

## 1. Diagrama entidad-relación

```mermaid
erDiagram
  PARCELAS ||--o{ CAMPANIAS_VINEDO : "una por añada"
  PARCELAS |o--o{ LOTES : "origen de"
  LOTES ||--o{ EVENTOS_PROCESO : "etapas del proceso"
  LOTES ||--o{ ANALISIS : "seguimiento en el tiempo"
  ANALISIS ||--o| PREDICCIONES : "evaluación del modelo"
  LOTES ||--o{ CATAS : "cata de la enóloga"
  LOTES ||--o{ ALMACENAMIENTO : "condiciones de guarda"
  LOTES ||--o{ DECISIONES : "decide Sergio"

  PARCELAS {
    int id PK
    string codigo UK "melga, ej. M03"
    float hectareas
    string valle
    string tipo_suelo
    string variedad "variedad plantada"
    int anio_plantacion
    text notas
  }
  CAMPANIAS_VINEDO {
    int id PK
    int parcela_id FK
    int anada "UK junto con parcela_id"
    float riego_horas "agua del año"
    string derecho_agua "agua del año"
    float temperatura_media "grados C"
    string viento
    string fertilizante
    string fungicidas
    text notas
  }
  LOTES {
    int id PK
    string codigo UK "nombre del lote (el que escribe la enóloga)"
    string codigo_trazabilidad UK "TUL-27-MAL-M03-001"
    string tanque
    datetime fecha
    bool es_demo
    string variedad
    int anada
    string region
    string tipo_vino "tinto, blanco, rosado"
    string estilo
    int parcela_id FK "origen, opcional"
    string destino_propuesto "reserva o consumo_fresco"
    string estado "vendimia ... vendido"
  }
  EVENTOS_PROCESO {
    int id PK
    int lote_id FK
    string etapa
    datetime fecha
    string recipiente "tanque o barrica"
    string responsable
    text notas
  }
  ANALISIS {
    int id PK
    int lote_id FK
    string id_cliente UK "evita duplicados sin conexión"
    string capturado_por
    datetime fecha
    string etapa "etapa en que se tomó la muestra"
    float fixed_acidity "las 11 del modelo, todas opcionales"
    float volatile_acidity
    float citric_acid
    float residual_sugar
    float chlorides
    float free_sulfur_dioxide
    float total_sulfur_dioxide
    float density
    float pH
    float sulphates
    float alcohol
    float acidez_total "opcional, no entra al modelo"
    float glucosa_fructosa "opcional"
    float acido_malico "opcional"
    float acido_lactico "opcional"
    float glicerol "opcional"
    float temperatura_muestra "opcional"
  }
  PREDICCIONES {
    int id PK
    int analisis_id FK "UK"
    float probabilidad
    string semaforo
    float umbral_usado
    json razones
    json advertencias
    string version_modelo
    datetime fecha
  }
  CATAS {
    int id PK
    int lote_id FK
    string id_cliente UK
    datetime fecha
    string catador
    string etapa
    int color "1 a 5"
    int limpidez "1 a 5"
    int aroma "1 a 5"
    int defectos "1 a 5"
    int acidez "1 a 5"
    int dulzor "1 a 5"
    int tanino "1 a 5"
    int cuerpo "1 a 5"
    int persistencia "1 a 5"
    float calificacion_global "0 a 10"
    text notas
  }
  ALMACENAMIENTO {
    int id PK
    int lote_id FK
    datetime fecha
    float temperatura "grados C"
    string luz
    float oxigeno_disuelto "mg/L"
    string tipo_cierre
    text notas
  }
  DECISIONES {
    int id PK
    int lote_id FK
    string decision "Premium, Mandar a cata, Estandar"
    string quien
    datetime fecha
    text comentario
    string version_modelo "NUEVO: versión del modelo vigente"
  }
  CONFIGURACION {
    int id PK "una sola fila"
    float umbral_activo
    float costo_falso_premium
    float costo_bueno_perdido
    datetime actualizado
    string actualizado_por
  }
```

`CONFIGURACION` no se relaciona con nada: es una sola fila con la regla de decisión activa. La configuración del código de trazabilidad (sección 3) vive en variables de entorno, no en esta tabla.

## 2. Qué es nuevo y qué ya existía

| Tabla | Estado | Cambios |
|---|---|---|
| `lotes` | existía | + `codigo_trazabilidad`, `variedad`, `anada`, `region`, `tipo_vino`, `estilo`, `parcela_id`, `destino_propuesto`, `estado`. El `codigo` (nombre del lote) sigue igual. |
| `analisis` | existía | Las **11 columnas del modelo se conservan** pero ahora aceptan vacío (ver sección 4). + `acidez_total`, `glucosa_fructosa`, `acido_malico`, `acido_lactico`, `glicerol`, `temperatura_muestra` y `etapa`, todas opcionales. Un lote puede tener muchos análisis. |
| `predicciones` | existía | Sin cambios. Solo existe para los análisis que se pudieron evaluar. |
| `decisiones` | existía | + `version_modelo` (la versión del modelo con la que se tomó la decisión). |
| `configuracion` | existía | Sin cambios. |
| `parcelas` | **nueva** | Melgas: código, hectáreas, valle, tipo de suelo, variedad plantada, año de plantación. |
| `campanias_vinedo` | **nueva** | Datos del viñedo por añada. Todo opcional salvo parcela y añada. |
| `eventos_proceso` | **nueva** | Historia del proceso del lote (etapa, fecha, recipiente, responsable). |
| `catas` | **nueva** | Evaluación sensorial. Es la tabla que servirá para reentrenar. |
| `almacenamiento` | **nueva** | Condiciones de guarda del lote. |

### Valores permitidos

| Campo | Valores |
|---|---|
| `etapa` y `estado` | `vendimia`, `fermentacion`, `malolactica`, `crianza`, `filtrado`, `embotellado` (y `vendido`, solo como estado) |
| `tipo_vino` | `tinto`, `blanco`, `rosado` |
| `destino_propuesto` | `reserva`, `consumo_fresco` |
| Atributos de la cata | enteros de 1 a 5; `calificacion_global` de 0 a 10 |

La web muestra las etapas con acento ("Fermentación", "Maloláctica"); la base guarda la forma sin acento.

### Cómo se evalúa un análisis

1. Si trae **las 11 variables del modelo**, se corre el modelo y se guarda su `prediccion`.
2. Si **faltan variables**, el análisis se guarda igual, **sin predicción**, y la app dice *"Sin evaluación: faltan X variables del modelo"*. No se inventan ni se rellenan valores.
3. En el lote, la evaluación que se muestra es la del **último análisis completo**. Los análisis posteriores incompletos aparecen en la línea de tiempo con su aviso.

### Decisiones de diseño que conviene confirmar con Sergio y la enóloga

- **Defectos (cata):** se calificó con la misma escala de 1 a 5 que los demás atributos. Se asumió **1 = sin defectos, 5 = defectos muy marcados** (al revés que el resto). La pantalla lo dice en la etiqueta. ❓ Confirmar con la enóloga.
- **Luz (almacenamiento):** se guarda como texto corto (por ejemplo "oscuro", "luz indirecta") porque Sergio no dijo si la medirá en lux. ❓ Confirmar.
- **Viento, fertilizante y fungicidas (viñedo):** son texto libre; Sergio no dio unidades. ❓ Confirmar.
- **Calificación global:** admite decimales (0 a 10) por si la enóloga usa medios puntos; la pantalla ofrece enteros.
- **Región y valle:** los lotes nuevos se crean con la región `Valle del Tulum` y el código de valle `TUL`, configurables (sección 3).
- **Tipo de vino:** se deduce de la variedad cuando es conocida (Malbec, Cabernet Franc y Syrah son tintos); si no, queda vacío.

## 3. Código de trazabilidad

Cada lote recibe **solo** un código al crearse, para pegarlo en el tanque o la barrica y para ubicar el lote por teléfono.

```
TUL-27-MAL-M03-001
│   │  │   │   └── consecutivo (001, 002…) dentro de la misma combinación
│   │  │   └────── melga M03
│   │  └────────── variedad: MAL = Malbec
│   └───────────── añada: 27 = 2027
└───────────────── valle: TUL = Valle del Tulum
```

- **Fácil de dictar:** solo letras mayúsculas, números y guiones, sin símbolos raros. Se acepta en minúsculas y se normaliza a mayúsculas.
- **No se repite:** el consecutivo cuenta los lotes con el mismo valle, añada, variedad y melga; además la base tiene una restricción única, y si dos capturas chocan se reintenta con el siguiente número.
- **No se puede cambiar** una vez creado.
- **La API valida el formato** de cualquier código que reciba (`GET /lotes/trazabilidad/{codigo}`, captura de análisis y cata por código). Un código mal escrito devuelve 422 con un ejemplo.
- **Datos que faltan:** añada desconocida = `00`, variedad desconocida = `XXX`, sin melga = `M00`. Los lotes de demostración quedan como `BPU-00-XXX-M00-001` (BPU = base pública).
- **Aparece** en la ficha del lote, en la tabla de Sergio, en el CSV y en un **código QR imprimible** (botón *Etiqueta QR* en la ficha). El QR contiene solo el código, no un enlace: la etiqueta pegada en un tanque sigue sirviendo aunque cambie la dirección de la app.

### Configurable (Sergio todavía no confirma cómo nombra sus lotes)

Variables de entorno (o archivo `.env`), con estos valores por omisión:

| Variable | Por omisión | Para qué |
|---|---|---|
| `TRAZ_FORMATO` | `{valle}-{anada}-{variedad}-{melga}-{n}` | Orden y separador de las partes. Se pueden quitar o reordenar `{valle}`, `{anada}`, `{variedad}` y `{melga}`; `{n}` (consecutivo) es obligatorio y va al final. Ejemplo: `{variedad}{anada}-{melga}-{n}` da `MAL27-M03-001`. |
| `TRAZ_VALLE` | `TUL` | Código de valle de los lotes nuevos (2 a 4 letras). |
| `TRAZ_REGION` | `Valle del Tulum` | Región de los lotes nuevos. |
| `TRAZ_ANCHO_N` | `3` | Dígitos del consecutivo. |
| `TRAZ_VARIEDADES` | (catálogo incluido) | JSON para agregar o cambiar abreviaturas: `{"Malbec": "MAL", "Bonarda": "BNR"}`. |

Cambiar el formato **no modifica los códigos ya emitidos**: esos se validan con el formato vigente solo cuando se escriben a mano, y un código viejo sigue localizando su lote porque la búsqueda es por coincidencia exacta.

## 4. Migraciones (Alembic)

| Revisión | Qué hace |
|---|---|
| `0001_esquema_inicial` | Crea el esquema que tenía la aplicación antes de este cambio (5 tablas), tal cual. |
| `0002_modelo_datos_trazabilidad` | Crea las 5 tablas nuevas, agrega las columnas nuevas, vuelve opcionales las 11 columnas del modelo y completa los datos que ya existían: cada lote recibe su código de trazabilidad; los lotes **DEMO** quedan como *blanco, añada desconocida, región: base pública*. |

- La API ejecuta las migraciones al arrancar. Una base creada **antes** de Alembic (la del prototipo) se reconoce, se marca como `0001` y se actualiza sin perder datos.
- Comandos útiles: `alembic upgrade head`, `alembic current`, `alembic downgrade 0001` (esto último solo si no hay análisis incompletos: no borra datos por su cuenta).

## 5. Flujo de un lote

El recorrido completo, de la vendimia a la decisión, está en [`flujo_usuarios.md`](flujo_usuarios.md).
