# Fase C: normalización

## Resumen

Las 5.000 curvas limpias están convertidas en **63.221 ventanas** de 3 d. Los ocho criterios pasan en las etapas de 200, 2.000 y 5.000.

### Configuración final

Hash `eeb7095b70821e03` (incluye la limpieza `cd564561b8d57e0f`), semilla 42.

| Paso | Valor |
|---|---|
| Agrupación | 10 min; grupo válido con >= 3 de 5 cadencias |
| Ventana | 432 grupos (3 d), paso 216 (1,5 d), >= 90 % válida, dentro de un segmento |
| Escala por estrella | flujo en ppm / ruido punto a punto a 10 min, calculado sin inyecciones |
| Recorte | solo hacia arriba, en 88.73 σ (percentil 99,9 de entrenamiento) |
| Canales | 0: flujo escalado (0 donde no es válido); 1: máscara (1 = válido) |

**Salidas** (`data/processed/`, fuera de git): `final/<conjunto>.npy` (n × 2 × 432, float32), `final/manifiesto.csv`, `inyecciones.csv` (360.000 filas: parámetros y semilla) y `escala_global.json`.

Para recuperar ppm: `x * sigma` del manifiesto, salvo en los puntos recortados.

### Criterios (5.000 curvas)

| Criterio | Resultado | Estado |
|---|---|---|
| 1. Cobertura en entrenamiento >= 90 % | 95,50 % | PASA |
| 2. Ninguna ventana cruza un hueco ni baja de 90 % válida | 0 cruzan; mínimo 90,05 % | PASA |
| 3. Entradas finitas | todas | PASA |
| 4. Mismo hash en dos corridas | 0 archivos distintos | PASA |
| 5. Profundidad y escala | prueba sintética dentro de ±1 %; error máximo de inversión 0,0001 σ | PASA |
| 6. Comprobación de implementación (retención al agrupar) | 1,0000 en todas las duraciones | PASA |
| 7. Sin fuga | 0 TIC en dos conjuntos; recorte calculado solo con entrenamiento | PASA |
| 8. `uv run pytest` | 25 de 25 | PASA |

El criterio 6 es casi automático por cómo está definido (grupos enteros dentro del tránsito): comprueba el código, **no** que el tránsito sea detectable.

**Sensibilidad sin las 22 fulgurantes (> 1 % de filas):** cobertura 95,52 % y retención 1,0000. La distribución escalada apenas cambia (percentil 99 de 19,1 frente a 19,8 σ).

### Ventanas por conjunto

| Conjunto | Estrellas | Ventanas |
|---|---|---|
| entrenamiento | 2.880 | 36.529 |
| validación | 720 | 9.000 |
| calibración | 720 | 9.161 |
| prueba | 480 | 5.980 |
| toi_real | 200 | 2.551 |

Ninguna estrella se queda sin ventanas. El 18,1 % de las ventanas toca el inicio o el final de un segmento (`cerca_hueco`). Las 66 pulsantes aportan 840 ventanas y llevan `pulsante_omitida = True`.

### Límites conocidos

- **Valores extremos negativos.** Como nunca se recorta hacia abajo, hay entradas de hasta −2.543 σ (entrenamiento). Un 0,15 % de los grupos está por debajo de −100 σ, casi todos en estrellas de variabilidad alta. Con error cuadrático, unas pocas estrellas pueden dominar la pérdida de la TCN: la fase D debe usar una pérdida robusta o justificar otra cosa.
- **La escala es de ruido, no de amplitud.** En las variables, la señal propia mide decenas o miles de σ (mediana de σ de las pulsantes: 8.075 ppm, frente a 677 del resto).
- **Recorte.** Afecta al 0,11 % de los grupos de entrenamiento: picos de estrellas variables.
- **Contexto.** 1,25 d (30 h) por lado cubre el percentil 90 de la memoria de las estrellas de variabilidad alta (26 h), no el 99 (57 h).
- **Huecos cortos.** Los saltos de hasta 0,5 d quedan dentro de la ventana, enmascarados.
- **Detectabilidad no medida.** No se ha comprobado que un modelo encuentre los tránsitos: eso es la fase D.
- **Limbo.** Coeficientes típicos con variación aleatoria, no por estrella; tránsitos centrales.

![Distribución del flujo escalado](figures/escala_distribucion.png)
![Ejemplos de ventanas](figures/ventanas_ejemplo.png)

## Historial

- D4: el usuario midió 0,25 % de puntos con |x| > 100 en 800 estrellas; en las 2.880 de entrenamiento es 0,22 %. No salta la regla.
- Justificación de D1 corregida por el usuario antes de medir (percentil 90, no 99).
- Una prueba estaba mal escrita (miraba una ventana que no contenía el tránsito) y se corrigió; el código probado no cambió.
- El histograma inicial de la distribución mostraba jorobas por el cambio de anchura de las barras; se sustituyó por la fracción acumulada.
- Ningún criterio se cambió después de medir.

### Criterios y decisiones (fijados el 2026-12-26 22:26, antes de medir)

**Fase B, aceptada por el usuario:** criterios vigentes como cierre, límite de la rama clásica a 8 y 12 h y estrellas fulgurantes por encima del 1 %. Motivo: la confirmación independiente con 300 estrellas pasa todo salvo una fulgurante real. Los resultados de esta fase se reportan además sin esas estrellas.

| Decisión | Valor |
|---|---|
| D1 ventana y paso | 3 d y 1,5 d |
| D2 agrupación | 10 min (5 cadencias desde el primer punto válido del segmento); grupo válido con >= 3 |
| D3 validez de ventana | >= 90 % de grupos válidos; lo que sobresale del segmento cuenta como inválido |
| D4 escala | (a) ruido punto a punto a 10 min (1,4826·MAD de diferencias / raíz de 2). Regla: pasar a (b) solo si más del 1 % de los grupos válidos de entrenamiento tienen \|x\| > 100 |
| Recorte | solo hacia arriba, en el percentil 99,9 de x sobre los grupos válidos de las 2.880 estrellas de entrenamiento |
| D5 pulsantes | entran con bandera y se reportan aparte |
| D6 inyecciones | tabla de parámetros y semilla 42; no se guardan inyectadas |
| D7 limbo | cuadrático, u1 = 0,3 y u2 = 0,2, variación uniforme de ±0,1; la profundidad es la central |

**Límite conocido (D1):** 1,25 d (30 h) de contexto por lado cubre el percentil 90 de la memoria de las estrellas de variabilidad alta (26 h), no el 99 (57 h).

| Criterio | Cómo se mide |
|---|---|
| 1. Cobertura >= 90 % | cadencias válidas en un grupo válido de una ventana aceptada / cadencias válidas, en entrenamiento |
| 2. Sin cruzar huecos, >= 90 % válida | un hueco es un salto > 0,5 d (cambio de segmento); los menores quedan enmascarados |
| 3. Entradas finitas | todas |
| 4. Reproducibilidad | mismo SHA-256 en dos corridas |
| 5. Profundidad y escala | en una curva sintética, profundidad en sigma dentro de ±1 %; al invertir, error < 0,001 sigma en puntos no recortados |
| 6. Comprobación de implementación | mediana de (con − sin inyección) / modelo agrupado, en grupos enteros dentro del tránsito, >= 0,99 por duración, curvas de entrenamiento |
| 7. Sin fuga | 0 TIC en dos conjuntos; recorte calculado solo con entrenamiento |
| 8. Tests | `uv run pytest` pasa |
