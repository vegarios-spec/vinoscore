# Pruebas manuales

Dos guías para hacer **con una persona, un teléfono y una computadora reales**. La revisión automática (axe en el CI) encuentra fallas de código, pero no sabe si la pantalla **se entiende** al oírla ni si la app **funciona de verdad** en un teléfono sin red.

Cómo usarlas: sigue los pasos en orden y, en cada tabla, marca **Pasa** o **No pasa** y escribe lo que viste u oíste. Si algo no pasa, no lo arregles en el momento: anótalo con tus palabras y pásalo al equipo.

| | Guía | Con qué |
|---|---|---|
| 1 | [Lector de pantalla en la computadora (Sergio)](#1-nvda-en-windows-con-chrome-vista-de-sergio) | NVDA + Chrome en Windows |
| 2 | [Lector de pantalla en el teléfono (enóloga)](#2-talkback-en-android-vista-de-la-enóloga) | TalkBack en Android |
| 3 | [Teléfono real: instalar, modo avión, sincronizar](#3-teléfono-real-instalar-modo-avión-y-sincronizar) | Android con Chrome, y la URL con HTTPS |

**Dirección que se prueba.** Para las guías 1 y 2 sirve cualquier copia de VinoScore con datos de demostración (por ejemplo `http://localhost:8000` con `iniciar.ps1`). Para la guía 3 hace falta la dirección **con HTTPS** que se publique: *por confirmar*. Sin HTTPS el navegador no ofrece instalar la app.

> **Importante:** estas pruebas guardan lotes de prueba. Hazlas con datos de demostración, nunca con datos reales de la finca.

---

## 1. NVDA en Windows con Chrome: vista de Sergio

**Preparación**

1. Instala NVDA (gratuito, nvaccess.org) y ábrelo (Ctrl + Alt + N).
2. Abre Chrome en `…/?rol=sergio` (o, desde el menú de perfil de la esquina, "Sergio").
3. Opcional, para copiar lo que NVDA dice: menú de NVDA → Herramientas → **Visor de voz**.
4. Prueba en **modo oscuro y en modo claro** (botón de tema en la barra superior). Lo que se oye debe ser igual.

**Teclas que vas a usar** (la "tecla NVDA" es Insert o Bloq Mayús):

| Tecla | Para qué |
|---|---|
| **Tab** / **Shift + Tab** | Pasar al siguiente o anterior elemento que se puede usar |
| **↓** / **↑** | Leer línea por línea (modo exploración) |
| **H** / **Shift + H** | Saltar entre encabezados |
| **T** | Saltar a la siguiente tabla |
| **F** | Saltar al siguiente campo |
| **B** | Saltar al siguiente botón |
| **Enter** o **Espacio** | Activar un botón |
| **Esc** | Cerrar la ficha cuando se abre encima |
| **NVDA + Tab** | Repetir lo que tiene el foco |
| **NVDA + Espacio** | Cambiar entre modo exploración y modo formulario |

**Pantallas**

| # | Pantalla y qué hacer | Qué debe anunciar | Pasa | No pasa | Comentario |
|---|---|---|---|---|---|
| S1 | **Al abrir la página.** Pulsa **H** varias veces. | Encabezados en orden: "VinoScore: regla de decisión y lotes" (nivel 1), "Regla de decisión", "Lotes" y el nombre del lote en la ficha. |  |  |  |
| S2 | **Regla de decisión: costos.** Ve con **F** a los dos costos. | Cada campo dice su nombre ("Costo de un falso Premium", "Costo de un buen vino vendido como estándar") y su ayuda. Si escribes `1,5` oyes un error, no un valor aceptado en silencio. |  |  |  |
| S3 | **Umbral.** Ve al control "Umbral" y mueve con ← y →. | Anuncia "Umbral" y **"Prometedor desde 0.50"** (cambia al moverlo). No solo un número suelto. |  |  |  |
| S4 | **Gráfica de costo.** Con Tab llega a la gráfica y usa ← y →. | Es **una sola parada** de Tab. Cada barra se anuncia como "Umbral 0.50: $… por cada 100 lotes", con ", el más barato" y ", regla activa" donde toque. |  |  |  |
| S5 | **Activar.** Ve al botón "Activar umbral …" y púlsalo. | Anuncia que la regla quedó activa ("Regla activada: Prometedor desde …"). Si ya estaba activa dice "Esta regla ya está activa". |  |  |  |
| S6 | **Filtros por semáforo.** Ve al grupo "Filtrar por semáforo". | Cada botón dice la **palabra** (Prometedor, Revisar en cata, Estándar) y cuántos lotes hay; nunca solo un color. Al activar uno se oye que quedó seleccionado. |  |  |  |
| S7 | **Búsqueda, Periodo y Tanque.** | Cada uno tiene nombre ("Buscar lote por código", "Periodo", "Tanque"). |  |  |  |
| S8 | **Tabla de lotes.** Pulsa **T** y recorre con Ctrl + Alt + flechas. | Se llama "Lotes". Encabezados de columna: Lote, Tanque, Fecha, Probabilidad, Decisión. Cada fila dice código, **probabilidad en %** y **la palabra del semáforo**. Los grupos por semáforo se anuncian como encabezado de grupo. |  |  |  |
| S9 | **Elegir un lote.** Con Tab llega a un lote y pulsa Enter. | El lote elegido se anuncia como **actual/seleccionado**. La ficha cambia a ese lote. (Anota si te enteras del cambio sin buscarlo con las flechas.) |  |  |  |
| S10 | **Ficha del lote.** Recórrela con **H** y **↓**. | "Ficha del lote": código, **semáforo con palabra**, **probabilidad**, qué significa ("Buen candidato para el sello Premium…"), "Factores principales", "Simulador", decisión actual. |  |  |  |
| S11 | **Simulador.** Cambia un valor (alcohol, densidad o cloruros). | Se oye la nueva probabilidad y, si cambia, "Pasaría de … a …" sin tener que buscarla. |  |  |  |
| S12 | **Decisión.** Elige Premium, Mandar a cata o Estándar y guarda. | Anuncia que se guardó, y la tabla muestra la decisión nueva. |  |  |  |
| S13 | **Ventana angosta.** Achica la ventana de Chrome a menos de 1024 px y abre un lote. | La ficha se abre encima y **el foco entra en ella**; Esc la cierra y el foco regresa a la tabla. |  |  |  |

**Al terminar, anota:** versión de Windows, versión de NVDA, versión de Chrome, fecha.

---

## 2. TalkBack en Android: vista de la enóloga

**Preparación**

1. Activa TalkBack: Ajustes → Accesibilidad → TalkBack. (En muchos teléfonos también se activa manteniendo pulsadas las dos teclas de volumen 3 segundos, si ese atajo está activado.)
2. Abre Chrome en la dirección de VinoScore (la vista de la enóloga es la que sale por defecto, o `…/?rol=enologa`).
3. Usa **los datos de demostración**.

**Gestos básicos** (pueden variar un poco según la marca y la versión de Android):

| Gesto | Para qué |
|---|---|
| Deslizar a la **derecha** / **izquierda** con un dedo | Siguiente / anterior elemento |
| **Doble toque** | Activar lo que tiene el foco |
| **Un toque** | Oír qué hay en ese punto de la pantalla |
| Deslizar **dos dedos** hacia arriba o abajo | Desplazar la pantalla |
| En los controles de lectura, elegir **Encabezados** y deslizar arriba o abajo | Saltar entre encabezados |

**Pantallas**

| # | Pantalla y qué hacer | Qué debe anunciar | Pasa | No pasa | Comentario |
|---|---|---|---|---|---|
| E1 | **Inicio.** Recorre toda la pantalla de izquierda a derecha. | Encabezado "Lotes de …"; el botón **"Capturar lote nuevo"**; encabezado "Recientes"; cada lote dice **código, tanque o fecha, probabilidad en % y la palabra del semáforo**. Nunca solo un color. |  |  |  |
| E2 | **Entrar a Capturar lote nuevo.** | Anuncia el encabezado "Lote nuevo" y el foco queda en el campo de código del lote. Hay un botón "Cancelar captura" (la flecha ← no se lee). |  |  |  |
| E3 | **Grupos de campos.** Avanza por la captura. | Cada grupo se anuncia: "Identificación", "Lo básico", "Acidez", "Azúcar, sal y sulfatos" y "Azufre". |  |  |  |
| E4 | **Cada campo de análisis.** Párate en uno (por ejemplo, alcohol). | Dice su **nombre** y su **rango normal con la unidad** ("Normal: a – b unidad"), y que es un campo de texto. Al escribir, el teclado es numérico y la tecla dice "Siguiente" (y "Listo" en el último). |  |  |  |
| E5 | **Valor fuera de lo normal.** Escribe un valor muy alto (por ejemplo, alcohol 25). | Se oye el aviso del campo (que el valor sale de lo normal) al estar en él. La captura **no se bloquea**. |  |  |  |
| E6 | **Campo vacío.** Deja uno en blanco y toca "Guardar y evaluar". | El foco pasa al **primer campo que falta** y se oye algo como: "nombre del campo, entrada no válida, **Falta este dato**". |  |  |  |
| E7 | **Guardar.** Llena todo y toca "Guardar y evaluar". | Al aparecer el resultado, **el foco salta solo y se oye "Resultado: Prometedor, 71 %"** (o la palabra y el porcentaje que toquen). |  |  |  |
| E8 | **Resultado.** Recórrelo de arriba abajo. | Código del lote; el significado ("Buen candidato… / Todavía no está claro… "); la frase "De cada 100 lotes … unos NN resultan de calidad alta"; "Factores principales" con 3 razones en palabras; los botones "Capturar otro lote" y "Volver a mis lotes". Si hay valores fuera de lo normal, se oye "Revisar estos datos" al aparecer. |  |  |  |
| E9 | **Sin red.** Pon el teléfono en modo avión y captura otro lote. | Se oye **"Sin conexión"** (aviso del banner) y, al guardar, el encabezado **"Guardado en tu teléfono"**. En el inicio, el lote sale como pendiente: "Esperando conexión para enviarse". |  |  |  |
| E10 | **Volver la red.** Quita el modo avión. | El aviso cambia y el lote deja de estar pendiente (hasta unos 20 segundos, o toca "Enviar ahora"). |  |  |  |

**Al terminar, anota:** modelo del teléfono, versión de Android, versión de TalkBack, versión de Chrome, fecha.

---

## 3. Teléfono real: instalar, modo avión y sincronizar

Esta prueba confirma lo que el README promete: que la app **se instala**, que **captura sin red** y que **al volver la red se sincroniza sin duplicar** el lote.

**Qué necesitas:** un teléfono Android con Chrome, la dirección **con HTTPS** de VinoScore y, en la computadora, la vista de Sergio abierta (`…/?rol=sergio`) para ver lo que llega.

Elige un **código de lote que no exista**, por ejemplo `CEL-` + la fecha de hoy (`CEL-1202-A`).

### A. Instalar la app

1. En el teléfono, abre Chrome y entra a la dirección con HTTPS.
2. Abre el menú de Chrome (⋮) y busca **"Instalar app"** (o "Agregar a la pantalla principal").
3. Confirma. Debe aparecer un ícono de **VinoScore** en la pantalla principal.
4. Abre VinoScore **desde ese ícono**. Debe abrirse como una app, sin la barra de direcciones del navegador.
5. **Con conexión**, deja que cargue el inicio por completo y entra una vez a "Capturar lote nuevo" (así queda todo listo para usarse sin red).

### B. Capturar sin red

1. **Activa el modo avión** (sin wifi ni datos).
2. Con la app abierta, toca **Capturar lote nuevo**.
3. Escribe el código de prueba y llena los 11 análisis con valores razonables (por ejemplo: densidad 0.9940, alcohol 11.2, pH 3.2, acidez fija 6.8, acidez volátil 0.28, ácido cítrico 0.33, azúcar residual 6.0, cloruros 0.045, sulfatos 0.48, SO₂ libre 35, SO₂ total 138).
4. Toca **Guardar y evaluar**.
5. Debe salir **"Guardado en tu teléfono"**. En el inicio, el lote debe aparecer como pendiente ("Esperando conexión para enviarse").
6. **Captura un segundo lote** (código distinto) para ver que se acumulan; el aviso debe decir "Pendientes: 2".

### C. Volver a la red y sincronizar

1. **Quita el modo avión.** No cierres la app.
2. Espera hasta unos 20 segundos o toca **"Enviar ahora"**.
3. Los dos lotes deben dejar de aparecer como pendientes y mostrar su **probabilidad y semáforo**.
4. En la computadora, en la vista de Sergio, busca el código de prueba en "Buscar lote por código". **Debe aparecer una sola fila** por cada lote (sin duplicados), con los mismos números que viste en el teléfono.
5. Prueba el caso difícil: captura un tercer lote en modo avión, **activa y desactiva el modo avión rápido** varias veces y espera. Sigue debiendo aparecer **una sola vez**.

### D. Abrir la app ya instalada sin red (puede fallar; anótalo)

1. Cierra VinoScore del todo (sácala de las apps recientes).
2. Con el **modo avión puesto**, ábrela desde el ícono.
3. Anota qué pasó: ¿abre?, ¿se ve el inicio?, ¿deja capturar? Esto **no es parte de lo que ya se prometió**: hoy el modo sin conexión es básico (guarda y reenvía capturas; no guarda fichas para consultarlas sin red). Sirve para decidir si hace falta la app nativa.

### Resultados

| # | Paso | Qué debe pasar | Pasa | No pasa | Comentario |
|---|---|---|---|---|---|
| C1 | A.2–A.3 | Chrome ofrece instalar y el ícono aparece |  |  |  |
| C2 | A.4 | Abre como app, sin barra de direcciones |  |  |  |
| C3 | B.4–B.5 | Sin red guarda y dice "Guardado en tu teléfono" |  |  |  |
| C4 | B.6 | Los dos lotes quedan pendientes ("Pendientes: 2") |  |  |  |
| C5 | C.2–C.3 | Con red se envían solos (o con "Enviar ahora") y salen con su resultado |  |  |  |
| C6 | C.4 | En la computadora, **una sola fila** por lote |  |  |  |
| C7 | C.5 | Con red intermitente sigue sin duplicarse |  |  |  |
| C8 | D | Abrir sin red: ¿qué pasa? (anota) |  |  |  |

**Datos del teléfono:**

| Dato | Valor |
|---|---|
| Modelo del teléfono | |
| Versión de Android | |
| Versión de Chrome | |
| Dirección probada (HTTPS) | |
| Fecha y hora | |
| Quién hizo la prueba | |

**Al terminar:** borra los lotes de prueba de la base que usaste o usa una base de demostración que se pueda reiniciar.
