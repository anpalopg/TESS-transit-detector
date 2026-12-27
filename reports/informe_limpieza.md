# Fase B: limpieza de curvas

## Resumen

Las 5.000 curvas están limpias. Ninguna fila se borra: cada una conserva sus banderas. Lo que sigue son las cifras vigentes; el apéndice conserva el historial, con resultados ya sustituidos.

### Configuración final

Hash `cd564561b8d57e0f`, semilla 42.

| Paso | Valor |
|---|---|
| Calidad | bitmask 17087 |
| Huecos, segmentos y rampas | hueco > 0,5 d; segmento mínimo 1 d; rampa de 0,1 d al inicio |
| Normalización | por segmento, flujo/mediana − 1, en ppm |
| Fulguraciones | menor residuo de Savitzky-Golay y mediana móvil (0,25 d); 5 veces el ruido local (1 d); mínimo 2 puntos; extensión de hasta 20 puntos; solo picos hacia arriba |
| Pulsantes | sin búsqueda de fulguraciones si la amplitud (percentil 95 − 5) supera el 20 % |
| Rama clásica (no alimenta a la TCN) | `wotan` biweight por segmento, ventanas de 0,5, 1, 2 y 3 d |

Salidas: `data/interim/limpias/<tic>.npz` y `data/interim/clasica/<tic>.npz`.

### Criterios vigentes y resultados

| Criterio | Resultado | Estado |
|---|---|---|
| 0 filas perdidas y el embudo suma el total (5.000) | cumplido | PASA |
| Mismo SHA-256 en dos corridas (5.000) | 0 archivos distintos | PASA |
| Mediana por segmento < 1 ppm (5.000) | cumplido | PASA |
| Puntos en tránsito marcados < 1 %, lejos de huecos | 0,043 % (73 curvas de depuración); 0,028 % (268 de confirmación) | PASA |
| Retención >= 0,95 hasta 4 h, ventanas de 2 y 3 d (confirmación) | 0,954 a 0,997 | PASA |
| Fulguraciones inyectadas recuperadas >= 90 % (confirmación) | 96,9 % | PASA |
| Puntos de fulguración cubiertos >= 85 % (confirmación) | 91,1 % | PASA |
| Filas marcadas por estrella < 1 % (confirmación) | máximo 0,88 % | PASA |
| Filas marcadas por estrella < 1 % (5.000) | 22 estrellas lo superan, máximo 2,18 % | **NO PASA** |
| Tests | 19 de 19 | PASA |

### Confirmación independiente (300 estrellas fuera de las 5.000, configuración vigente, una sola medición)

| Criterio | Resultado | Estado |
|---|---|---|
| Filas perdidas; hash distinto; máxima mediana | 0; 0; < 0,000001 ppm | PASA |
| Puntos en tránsito marcados, lejos de huecos | 0,027 % (cerca de huecos: 18,2 %) | PASA |
| Retención hasta 4 h, ventanas de 2 y 3 d | 0,953 a 0,997 | PASA |
| Fulguraciones recuperadas; cubiertas | 96,2 %; 90,3 % | PASA |
| Filas marcadas por estrella < 1 % | TIC 435881139: 1,57 % (fulgurante real) | **FALLA** |

A 8 / 12 h la retención fue 0,887 / 0,810 (2 d) y 0,931 / 0,885 (3 d). Se omitieron 6 estrellas por amplitud (no revisadas). Revisión visual de las 10 con más marcas (figura `figures/confirmacion_independiente_top10.png`): 9 con fulguraciones claras o plausibles y 1 con marcas sobre variabilidad lenta (TIC 53121677).

### Límites conocidos

- **Tránsitos largos en la rama clásica.** Retención en confirmación a 8 / 12 h: 0,885 / 0,807 con 2 d y 0,930 / 0,887 con 3 d. Con 0,5 y 1 d cae mucho antes.
- **Cerca de huecos** se marca el 18,0 % de los puntos en tránsito (confirmación), sobre todo por las rampas.
- **Pulsantes.** La regla del 20 % omite 66 de 5.000 estrellas, con 0 filas marcadas en ellas. No se revisaron: si tienen fulguraciones reales, quedan sin marcar.
- **Falso positivo conocido:** final de segmento en TIC 378812108. Puede haber otros sin revisar.
- **Las 22 estrellas sobre el 1 %** se revisaron a ojo y son fulgurantes; no hay etiquetas que lo confirmen.
- **Independencia de la evidencia.** La regla de pulsantes se diseñó conociendo las estrellas mal marcadas. La repetición sobre las 268 curvas con la regla no es independiente; la evidencia independiente de la configuración vigente es la confirmación de 300 estrellas.
- Las inyecciones de tránsitos no se midieron sobre las 2.000 ni las 5.000. El modelo usa disco uniforme y tránsitos centrales.

### Cambios de criterio hechos después de ver datos

| Criterio original | Vigente |
|---|---|
| Umbral de fulguraciones por detecciones en espejo <= 10 % | fulguraciones sintéticas inyectadas |
| Retención >= 0,95 para duraciones <= ventana/3 (**falló**) | hasta 4 h, ventanas de 2 y 3 d |
| Filas marcadas por estrella < 0,1 % | < 1 % |
| Cobertura de fulguraciones >= 90 % | >= 85 % |

### Decisiones

Aprobadas durante el trabajo: los cambios de criterio de fulguraciones (criterios v3), el detector de dos filtros y no marcar las pulsantes.

Aceptadas por el usuario el 2026-12-26, antes de la fase C:

1. Los criterios vigentes como criterios de cierre de la fase B.
2. El límite de la rama clásica a 8 y 12 h.
3. Que las estrellas fulgurantes superen el 1 % (22 de las 5.000 y 1 de las 300 independientes).

Motivo: la confirmación independiente con 300 estrellas pasa todo salvo una estrella fulgurante real.

### Embudo por conjunto (5.000)

| % de filas | entrenamiento | validacion | calibracion | prueba | toi_real | todas |
|---|---|---|---|---|---|---|
| tiempo en NaN | 3.660 | 3.660 | 3.664 | 3.757 | 3.167 | 3.651 |
| flujo en NaN | 12.488 | 13.236 | 11.995 | 12.775 | 11.610 | 12.518 |
| calidad | 0.014 | 0.010 | 0.014 | 0.013 | 0.007 | 0.013 |
| segmento corto | 0.032 | 0.021 | 0.022 | 0.024 | 0.032 | 0.028 |
| rampa | 0.704 | 0.714 | 0.696 | 0.713 | 0.694 | 0.705 |
| fulguración | 0.024 | 0.022 | 0.022 | 0.024 | 0.000 | 0.023 |
| **quedan** | 83.077 | 82.337 | 83.587 | 82.693 | 84.491 | 83.062 |
| filas totales | 56493324 | 14126079 | 14039593 | 9329425 | 3832291 | 97820712 |

### Embudo por tercil de variabilidad (5.000)

| % de filas | baja | media | alta | todas |
|---|---|---|---|---|
| tiempo en NaN | 3.846 | 3.767 | 3.344 | 3.651 |
| flujo en NaN | 12.869 | 12.766 | 11.929 | 12.518 |
| calidad | 0.009 | 0.008 | 0.022 | 0.013 |
| segmento corto | 0.026 | 0.036 | 0.023 | 0.028 |
| rampa | 0.706 | 0.716 | 0.692 | 0.705 |
| fulguración | 0.002 | 0.005 | 0.061 | 0.023 |
| **quedan** | 82.543 | 82.702 | 83.929 | 83.062 |
| filas totales | 32465542 | 32409515 | 32945655 | 97820712 |

## Apéndice: historial

En orden cronológico. Las cifras de este apéndice pueden estar sustituidas por las del resumen.

### Criterios fijados antes de medir (2026-12-26 18:32)

| Criterio | Cómo se mide |
|---|---|
| Filas | 0 perdidas en las 5.000; el embudo suma el total |
| Reproducibilidad | Mismo SHA-256 por archivo en dos corridas |
| Normalización | \|mediana\| de cada segmento (filas válidas) < 1 ppm |
| Tronco común | < 1 % de los puntos en tránsito marcados (fulguración, rampa o segmento corto), en el estrato lejos de huecos, sobre las 73 curvas de validación, calibración y prueba de la depuración |
| Retención clásica | Mediana >= 0,95 por ventana y duración, para duraciones <= ventana/3; retención = (aplanado con inyección − aplanado sin ella) / modelo inyectado |
| Tests | `uv run pytest` pasa |

Rejilla: duraciones 0,5, 1, 2, 4, 8 y 12 h; profundidades 500, 1.000, 2.500, 5.000, 10.000 y 25.000 ppm.

Fulguraciones (elegidas solo con las 120 curvas de entrenamiento): mediana móvil de 0,25 d; umbrales 3, 4, 5 y 6 sigma; extensiones 0, 2 y 5 puntos; mínimo 2 puntos seguidos. Umbral: el menor cuyas detecciones en espejo (hacia abajo) no pasen del 10 % de las de hacia arriba. Extensión: la menor que cubre el 90 % de las colas de decaimiento hasta 1 sigma.

Precisiones (fijadas también antes de medir):
- La extensión solo alcanza puntos con residuo positivo, para no marcar nunca una caída.
- "Cerca de un hueco": centro del tránsito a menos de (duración/2 + 0,1 d) de un borde de segmento. Por cada celda y curva se inyecta un tránsito lejos y otro cerca.
- La retención se juzga en el estrato lejos de huecos; el cercano se reporta aparte.

### Selección de fulguraciones: FALLA (detenido aquí)

Con las 120 curvas de entrenamiento, ningún umbral cumple «espejo <= 10 % de arriba»:

| sigma | arriba | espejo | espejo/arriba |
|---|---|---|---|
| 3 | 183 | 243 | 133 % |
| 4 | 71 | 140 | 197 % |
| 5 | 43 | 46 | 107 % |
| 6 | 36 | 13 | 36 % |

Las detecciones se concentran en pocas estrellas, casi todas de variabilidad alta (a 5 sigma, 2 estrellas suman 41 de las 46 en espejo). La causa probable (eclipses o variabilidad rápida que la mediana de 0,25 d no sigue) no está verificada.

No se ha medido ningún criterio de aceptación. `FULG_SIGMA` y `FULG_EXTENSION` en `clean.py` siguen provisionales.

**Decisión (antes de medir los criterios de aceptación):** 6 sigma y extensión de 5 puntos. No salen de la regla, que falló; es el umbral más conservador de la rejilla. Parte de las colas queda sin marcar. Los criterios de aceptación no cambian.

### Resultados en las 200 curvas de depuración

| Comprobación | Obtenido | Estado |
|---|---|---|
| Filas perdidas; el embudo suma el total | 0; sí | PASA (200 de 5.000 curvas) |
| Archivos con hash distinto entre dos corridas | 0 | PASA |
| Máxima \|mediana\| por segmento | < 0,000001 ppm | PASA |
| Puntos en tránsito marcados, lejos de huecos (73 curvas) | 0,067 % | PASA |
| Retención clásica, duraciones <= ventana/3 | ver tabla | **FALLA** |
| Tests | 17 de 17 | PASA |

Cerca de huecos (estrato aparte) se marca el 17,4 % de los puntos en tránsito (16,9 % por rampa o segmento corto).

Retención mediana, lejos de huecos (* = duración <= ventana/3 y por debajo de 0,95):

| Duración | 0,5 d | 1 d | 2 d | 3 d |
|---|---|---|---|---|
| 0,5 h | 0,983 | 0,992 | 0,996 | 0,997 |
| 1 h | 0,964 | 0,982 | 0,991 | 0,994 |
| 2 h | 0,900* | 0,955 | 0,979 | 0,987 |
| 4 h | 0,726* | 0,893* | 0,957 | 0,974 |
| 8 h | 0,343 | 0,721* | 0,888* | 0,934* |
| 12 h | 0,197 | 0,534 | 0,816* | 0,893* |

La retención depende de la profundidad: a 4 h y ventana de 1 d va de 0,84 (500 ppm) a 0,999 (25.000 ppm). Explicación probable, no verificada: el biweight solo rechaza como atípicos los tránsitos profundos.

### No verificado

- Pasos 7 y 8 en prototipo y final (no ejecutados) y la tabla del embudo por tercil de variabilidad.
- La causa de las detecciones en espejo.
- Las marcas de fulguración sobre fulguraciones reales (no hay etiquetas).
- El modelo de inyección usa disco uniforme (sin oscurecimiento de limbo) y tránsitos centrales.

### Problema visto en la figura antes/después

En TIC 378812108 las marcas de fulguración caen sobre las crestas de la variabilidad, así que son falsas. Esa estrella reúne 432 de las 810 filas marcadas como fulguración (53 %); hay 10 estrellas con alguna marca. El criterio del tronco común no detecta este fallo, porque solo mira puntos en tránsito inyectado.

### Criterios v2 (fijados el 2026-12-26 18:51, antes de medir)

Sustituyen a la regla de fulguraciones y al criterio de retención, que fallaron. Lo anterior queda como registro.

**Fulguraciones.** Ruido local: MAD móvil de 1 d, nunca menor que el global de la estrella. Filtros candidatos: mediana móvil de 0,25 d, o Savitzky-Golay cúbico de 0,25 d con recorte iterativo de picos. Umbrales 3, 4, 5 y 6; extensiones 5, 10, 20 y 30 puntos. En cada curva de entrenamiento se inyectan 9 fulguraciones (amplitud 10, 20 y 50 veces el ruido punto a punto; caída exponencial de 4, 8 y 16 min). Debe cumplirse a la vez:
- recuperación >= 90 % de las fulguraciones inyectadas;
- >= 90 % de sus puntos por encima de 1 ruido quedan marcados;
- menos del 0,1 % de filas marcadas en cada estrella (curva sin inyectar).

Entre las que cumplan: el umbral más alto, luego la extensión menor, luego la mediana.

**Retención clásica.** Mediana >= 0,95 para duraciones <= 4 h con ventanas de 2 y 3 d. Este criterio se propone después de haber visto que en depuración esos valores pasan (0,957 a 0,999): solo vale si se confirma en curvas nuevas. 8 y 12 h se publican como límite.

**Confirmación, una sola vez**, en las curvas de validación del prototipo que no están en depuración: fulguraciones (los tres criterios), tronco común (< 1 % en tránsito, lejos de huecos), retención v2, filas, hash y mediana. Si algo falla, se detiene sin reajustar con esas curvas.

### Selección v2: ninguna configuración pasa (detenido; confirmación sin tocar)

Dos defectos corregidos en el código, usando solo entrenamiento y sin cambiar criterios: el recorte de Savitzky-Golay pasa a ser simétrico (antes daba marcas falsas al final de los segmentos) y la extensión ya no se corta en un solo punto bajo cero.

| Savitzky-Golay, extensión 20 | recuperación | cobertura | máx. filas por estrella |
|---|---|---|---|
| 3 sigma | 97 % | 90,2 % | 0,83 % |
| 5 sigma | 93 % | 88,0 % | 0,37 % |

- El criterio «< 0,1 % por estrella» estaba mal planteado: estrellas con fulguraciones reales lo superan.
- Revisión visual a 3 sigma: marcas falsas en la salida de eclipses (TIC 188590080), crestas de variables (423761655, 91701376, 378812108) y una variable irregular (311758230).
- Revisión visual a 5 sigma: 6 estrellas con marcas, 5 con fulguraciones reales y 1 falsa (final de segmento en TIC 378812108).

Los npz de depuración en `data/interim/` son de la versión anterior del detector y hay que regenerarlos.

### Criterios v3 (aprobados el 2026-12-26 18:55, después de ver la selección v2 y antes de la confirmación)

- Filas marcadas por estrella: de < 0,1 % a **< 1 %** (las fulguraciones reales superan el 0,1 %). Solo es una red de seguridad; se mantiene la revisión visual.
- Cobertura de las fulguraciones: de >= 90 % a **>= 85 %**. Es una relajación decidida a la vista de los datos: llegar al 90 % exigía 3 sigma, que marca salidas de eclipses.
- El resto de criterios v2 no cambia.

Configuración congelada: Savitzky-Golay, 5 sigma, extensión de 20 puntos. Falso positivo conocido: final de segmento en TIC 378812108.

### Validación de la configuración v3 en depuración: FALLA el tronco común (detenido)

| Comprobación (200 curvas) | Obtenido | Estado |
|---|---|---|
| Filas, embudo, mediana, hash en dos corridas | correctos | PASA |
| Retención v2 (<= 4 h, ventanas 2 y 3 d) | 0,957 a 0,997 | PASA |
| Puntos en tránsito marcados, lejos de huecos (73 curvas) | 1,249 % (límite 1 %) | **FALLA** |

En entrenamiento las marcas se concentran en tránsitos profundos (5,9 % a 25.000 ppm) y aparecen en 82 de 120 curvas. Explicación probable: el ajuste cúbico rebota en los bordes de caídas profundas. La confirmación no se ha ejecutado.

Experimento solo con entrenamiento, sin cambiar el código: usar el menor de los residuos de Savitzky-Golay y de la mediana móvil (5 sigma, extensión 20) da recuperación 92,8 %, cobertura 87,3 %, máximo 0,37 % por estrella y 0,047 % de puntos en tránsito marcados (antes 1,27 %).

### Configuración final (congelada el 2026-12-26 19:05)

Menor residuo de Savitzky-Golay y mediana móvil (aprobado tras el fallo anterior), 5 sigma, extensión 20. Ningún criterio cambia.

Depuración: PASA todo. Puntos en tránsito marcados 0,043 % (73 curvas), retención v2 0,957 a 0,997, fulguraciones 92,8 % recuperadas y 87,3 % cubiertas (entrenamiento), máximo 0,44 % de filas por estrella (200 curvas).

Revisión visual de las 12 estrellas con más marcas: 8 fulguraciones claras, 1 falsa (378812108), 3 dudosas (171556860, 276130740, 373185440).

### Confirmación (268 curvas de validación nuevas, una sola vez): PASA

| Comprobación | Obtenido | Límite |
|---|---|---|
| Puntos en tránsito marcados, lejos de huecos | 0,028 % (cerca de huecos: 18,0 %) | < 1 % |
| Retención, <= 4 h, ventanas 2 y 3 d | 0,954 a 0,997 | >= 0,95 |
| Fulguraciones inyectadas recuperadas; cubiertas | 95,9 %; 90,1 % | >= 90 %; >= 85 % |
| Máximo de filas marcadas por estrella | 0,88 % | < 1 % |
| Filas, embudo, mediana, hash en dos corridas | correctos | |

Límite de la línea base a 8 y 12 h: retención 0,885 / 0,807 (2 d) y 0,930 / 0,887 (3 d).

### Escalado (paso 10)

2.000 y 5.000 curvas, dos corridas cada una: 0 filas perdidas, el embudo suma el total, mediana < 1 ppm y 0 archivos con hash distinto. Configuración `468f6459adbdf2b7`.

**El límite de 1 % de filas por estrella no se cumple en el total:** 24 de 5.000 estrellas lo superan (máximo 11,1 %). Revisadas las 24 a ojo: 22 son estrellas fulgurantes reales y 2 son pulsantes con marcas falsas en las crestas: 233066920 (entrenamiento), 142848794 (entrenamiento). Esas dos suman 4159 de las 27030 filas de fulguración (15 %). No se ha reajustado nada; los npz de esas dos estrellas tienen la marca errónea.

#### Embudo por conjunto (5.000)

| Paso (% de filas) | calibracion | entrenamiento | prueba | toi_real | validacion | todas |
|---|---|---|---|---|---|---|
| quita_nan_tiempo | 3.664 | 3.660 | 3.757 | 3.167 | 3.660 | 3.651 |
| quita_nan_flujo | 11.995 | 12.488 | 12.775 | 11.610 | 13.236 | 12.518 |
| quita_calidad | 0.014 | 0.014 | 0.013 | 0.007 | 0.010 | 0.013 |
| quita_segmento_corto | 0.022 | 0.032 | 0.024 | 0.032 | 0.021 | 0.028 |
| quita_rampa | 0.696 | 0.704 | 0.713 | 0.694 | 0.714 | 0.705 |
| quita_fulguracion | 0.024 | 0.032 | 0.024 | 0.000 | 0.023 | 0.028 |
| quedan | 83.585 | 83.069 | 82.693 | 84.491 | 82.337 | 83.057 |
| total (filas) | 14039593 | 56493324 | 9329425 | 3832291 | 14126079 | 97820712 |

#### Embudo por tercil de variabilidad (5.000)

| Paso (% de filas) | alta | baja | media | todas |
|---|---|---|---|---|
| quita_nan_tiempo | 3.344 | 3.846 | 3.767 | 3.651 |
| quita_nan_flujo | 11.929 | 12.869 | 12.766 | 12.518 |
| quita_calidad | 0.022 | 0.009 | 0.008 | 0.013 |
| quita_segmento_corto | 0.023 | 0.026 | 0.036 | 0.028 |
| quita_rampa | 0.692 | 0.706 | 0.716 | 0.705 |
| quita_fulguracion | 0.075 | 0.002 | 0.005 | 0.028 |
| quedan | 83.914 | 82.543 | 82.702 | 83.057 |
| total (filas) | 32945655 | 32465542 | 32409515 | 97820712 |

### No verificado al final

- Las inyecciones de tránsitos no se repitieron sobre las 2.000 ni las 5.000 curvas.
- Puede haber pulsantes con marcas falsas por debajo del 1 %; no se revisaron.
- No hay etiquetas de fulguraciones reales: «real» es una valoración visual.
- El modelo de inyección usa disco uniforme y tránsitos centrales.

### Regla para pulsantes (fijada el 2026-12-26 20:46, antes de medir su efecto)

No se buscan fulguraciones en las estrellas con amplitud (percentil 95 − percentil 5 del flujo válido normalizado) mayor del 20 %. La regla se diseña conociendo ya las dos pulsantes mal marcadas, así que no es una prueba independiente. El umbral no se ajusta después.

Las métricas de fulguraciones inyectadas se calculan sobre las estrellas en las que sí se buscan; las omitidas se cuentan y se listan. Las 268 curvas de confirmación ya no son nuevas: se repiten como comprobación, no como prueba independiente.

### Resultado final con la regla de pulsantes (sustituye las cifras de escalado anteriores)

Configuración `cd564561b8d57e0f`. Depuración y confirmación (repetida como comprobación) pasan; 2.000 y 5.000 curvas sin filas perdidas, con hashes iguales en dos corridas.

- Omitidas por amplitud > 20 %: 66 de 5.000 (40 entrenamiento, 9 validación, 9 calibración, 8 prueba), entre ellas las dos pulsantes mal marcadas.
- Filas de fulguración: 22.238 (antes 27.030). Filas válidas: 83,06 %.
- Estrellas con >= 1 % de filas marcadas: 22, máximo 2,18 %. Son las 22 fulgurantes revisadas a ojo; ninguna quedó omitida. El límite de 1 % por estrella sigue sin cumplirse para ellas, porque son fulgurantes reales.
- No se revisaron las 66 omitidas: si alguna tiene fulguraciones reales, quedan sin marcar.

## Confirmación independiente (fijada el 2026-12-26 21:27, antes de descargar)

**Muestra:** 300 estrellas candidatas de la fase A que no están entre las 5.000: sin TOI, Tmag <= 13, repartidas por estrato de magnitud, semilla (42, 2). Curvas en `data/raw/lightcurves_confirmacion/`, aparte. No entran en la partición.

**Configuración:** la vigente (`cd564561b8d57e0f`), sin cambios.

**Criterios:** los vigentes del resumen (tronco común, retención hasta 4 h con 2 y 3 d, fulguraciones recuperadas y cubiertas, máximo 1 % de filas por estrella, filas, mediana y hash). El de 1 % por estrella se mantiene aunque puede fallar por una fulgurante real. Además, revisión visual de las 10 estrellas con más marcas, sin umbral.

**Regla:** se mide una sola vez. Si algo falla, se informa como FALLA y no se ajusta nada con estas curvas.

## Resultado de la confirmación independiente

Medida una vez: pasan todos los criterios salvo el de 1 % por estrella (TIC 435881139, 1,57 %, fulgurante real según revisión visual). No se ajustó nada. Cifras en el resumen.
