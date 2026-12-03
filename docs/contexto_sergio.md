# Contexto de Sergio García (socio formador)

Este documento resume **lo que Sergio dijo en dos videos** sobre su finca y lo que espera del proyecto. Cualquier sesión de trabajo debe leerlo antes de cambiar el producto, los textos o la presentación.

> **Regla de este documento:** solo está aquí lo que Sergio (o el profesor, donde se indica) dijo. No se inventó nada más. Lo que no se sabe está en [`pendientes.md`](pendientes.md).

---

## 1. Quién es y dónde está

- Sergio García es **contador**, de unos **60 años**, **argentino**.
- La finca familiar está en **San Juan, Argentina**, en el **Valle del Tulum**, a unos **400 m de altura**.
- Es **desierto**: llueven unos **24 mm al año**. Se riega con **agua de deshielo**, por derecho de agua.
- Tiene **14.5 hectáreas**: 6 compradas en 2020 y 8.5 en 2026.
- Trabaja con su familia:
  - su **padre**, de 85 años;
  - su **hermano**, en operaciones;
  - su **sobrina**, que será la **enóloga**;
  - **dos sobrinos geólogos**.
- La meta es un **legado familiar**.

## 2. Qué hace hoy y qué planea

- **Todavía no hace su primera producción de vino.**
- Hoy vende **uva de mesa**, **uva para pasas** (Moscatel de Alejandría) y **mosto concentrado** (Cereza criolla).
- Después de la **cosecha de febrero** plantará **parcelas de prueba (melgas)** de **Malbec, Cabernet Franc y Syrah**. Tardan unos **3 años**. Con ellas comparará producción, calidad, color, ganancia y adaptación al suelo.
- Está haciendo **análisis de suelo por zonas**.
- **Acepta plantar una variedad nueva si los datos lo dicen.**

## 3. Qué dijo el profesor y cómo lo tomó Sergio

- Como **aún no hay datos de la finca**, el equipo usa una **base pública** (propiedades fisicoquímicas del vino y la calificación de un sommelier). Es una **prueba de concepto**.
- Sergio: *"lo que hagan no lo puedo usar este año, pero el año que viene sí"*.

## 4. Qué pidió

Una **app móvil o web** donde:

- el equipo **captura los datos**;
- él **mete el lote o caldo**, **ve cómo está** y **sabe si es prometedor**.

Quiere definir:

- la **base de datos**;
- el **proceso**;
- el **tiempo de recolección** y **cada cuánto se actualiza** el dato.

Cómo se usaría el resultado:

- El **primer análisis del caldo** decide si el lote va para **reserva** (se guarda) o para **consumo fresco**.
- Las **mediciones siguientes del mismo lote** dicen **cuál es el mejor momento** para sacarlo de la barrica y **embotellar o vender**.

## 5. Qué hay que registrar de cada vino

| Grupo | Qué se registra |
|---|---|
| **Identidad** | Variedad, añada, región, tipo de vino, estilo y lote |
| **Proceso** | Fecha de vendimia, fermentación, maloláctica, crianza, filtrado (en qué etapa) y embotellado |
| **Laboratorio** | pH, acidez volátil, acidez total, alcohol, glucosa y fructosa, SO₂ libre y total, ácido málico y láctico |
| **Sensorial** (lo evalúa la enóloga) | Color, limpidez, aroma, defectos, acidez, dulzor, tanino, cuerpo y persistencia |
| **Almacenamiento** | Temperatura, luz, oxígeno disuelto total, tipo de cierre y tiempo; y el seguimiento del mismo lote con catas comparables |
| **Del viñedo** (fenotipo y manejo) | Agua del año, temperatura, viento, fertilizante, riego y fungicidas |

## 6. Cómo traduce lo que se siente a datos

| Lo que se siente | Dónde se mide |
|---|---|
| **Fresco** | Acidez y pH |
| **Pesado o cálido** | Alcohol y glicerol |
| **Huele a vinagre** | Acidez volátil |
| **Oxidado** | Oxígeno y SO₂ |
| **Olor sulfuroso** | Exceso de sulfitos |
| **Turbio** | Problema microbiológico |

Su frase: **"sin contexto, los números son aleatorios"**.

## 7. El reto

**"Del suelo a la copa: ¿puede la inteligencia artificial decidir qué vino merece llegar al mundo?"**

Etapas:

1. Planeación.
2. Extracción y transformación de datos.
3. Modelo de calidad (supervisado).
4. Perfiles de caldos y propuestas de mezcla (no supervisado).
5. Diseño de la solución, web y presentación.

## 8. Choque entre el prototipo y lo que Sergio necesita

Esto debe decirse tal cual en las limitaciones de la presentación y del [README](../README.md):

- El modelo se entrenó con vino **BLANCO terminado** (Vinho Verde, Portugal). Sergio hará **TINTOS en Argentina** y medirá **caldos en proceso**.
- El modelo usa **cloruros, sulfatos, densidad, ácido cítrico y azúcar residual**, que **Sergio no mencionó**.
- El modelo **no usa** ácido málico, ácido láctico, glucosa ni fructosa, ni **datos de proceso**.

Por eso el prototipo es una **prueba de concepto**: muestra cómo funcionaría la herramienta, pero no se puede usar todavía con vinos de la finca.
