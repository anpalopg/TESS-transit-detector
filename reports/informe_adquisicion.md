# Informe de adquisición (consulta 2026-12-26)

Pasos sin ejecutar: ninguno.

## Comprobaciones y cifras (referencia vs. obtenido)

| PASO | COMPROBACIÓN | ESPERADO | OBTENIDO | PASA/FALLA |
| --- | --- | --- | --- | --- |
| paso0 | 16 sectores enteros únicos en [1,109] | 16 | 16 | PASA |
| paso0 | PARTICION suma 1 | 1.0 | 1.0 | PASA |
| paso1 | a. sector del nombre == sector pedido | 0 | 0 | PASA |
| paso1 | b. (tic, sector) sin duplicados | 0 | 0 | PASA |
| paso1 | b. archivo único | 0 | 0 | PASA |
| paso1 | c. total de curvas | 252828 (±1%) | 252828 | PASA |
| paso1 | c. curvas sector 2 | 15994 (±1%) | 15994 | PASA |
| paso1 | c. curvas sector 11 | 19990 (±1%) | 19990 | PASA |
| paso1 | c. curvas sector 20 | 19967 (±1%) | 19967 | PASA |
| paso1 | c. curvas sector 27 | 19997 (±1%) | 19997 | PASA |
| paso1 | c. curvas sector 29 | 19995 (±1%) | 19995 | PASA |
| paso1 | c. curvas sector 37 | 19991 (±1%) | 19991 | PASA |
| paso1 | c. curvas sector 43 | 19995 (±1%) | 19995 | PASA |
| paso1 | c. curvas sector 48 | 19996 (±1%) | 19996 | PASA |
| paso1 | c. curvas sector 63 | 11053 (±1%) | 11053 | PASA |
| paso1 | c. curvas sector 64 | 12101 (±1%) | 12101 | PASA |
| paso1 | c. curvas sector 75 | 11845 (±1%) | 11845 | PASA |
| paso1 | c. curvas sector 78 | 9923 (±1%) | 9923 | PASA |
| paso1 | c. curvas sector 87 | 12994 (±1%) | 12994 | PASA |
| paso1 | c. curvas sector 92 | 12999 (±1%) | 12999 | PASA |
| paso1 | c. curvas sector 97 | 13000 (±1%) | 13000 | PASA |
| paso1 | c. curvas sector 100 | 12988 (±1%) | 12988 | PASA |
| paso1 | c. estrellas distintas | 183417 (±1%) | 183417 | PASA |
| paso1 | c. estrellas en 1 sectores | 147549 (±1%) | 147549 | PASA |
| paso1 | c. estrellas en 2 sectores | 21223 (±1%) | 21223 | PASA |
| paso1 | c. estrellas en 3 sectores | 6860 (±1%) | 6860 | PASA |
| paso1 | c. estrellas en 4 sectores | 3275 (±1%) | 3275 | PASA |
| paso1 | c. estrellas en 5-9 sectores | 4510 (±1%) | 4510 | PASA |
| paso1 | d. líneas curl == filas | 252828 | 252828 | PASA |
| paso1 | e. sin _tp.fits ni fast-lc | 0 | 0 | PASA |
| paso2 | tid sin nulos | 0 | 0 | PASA |
| paso2 | filas (TOI clasificados) | 8173 (±1%) | 8173 | PASA |
| paso2 | estrellas distintas | 7833 (±1%) | 7833 | PASA |
| paso2 | nulos pl_orbper | 109 | 109 | PASA |
| paso2 | nulos pl_trandurh | 4 | 4 | PASA |
| paso2 | nulos st_rad | 631 | 631 | PASA |
| paso2 | clasificaciones conocidas | PC,FP,CP,KP,APC,FA | solo esas | PASA |
| paso2 | len(toi_por_estrella) == tid únicos | 7833 | 7833 | PASA |
| paso2 | clasificaciones mixtas contadas y listadas | informativo | 61: {'CP,PC': 33, 'CP,KP': 7, 'FP,PC': 5, 'FA,PC': 4, 'CP,FA': 3, 'KP,PC': 3, 'APC,CP': 2, 'CP,FP': 2, 'APC,FP': 1, 'APC,PC': 1} | PASA |
| paso2 | estrellas con TOI en el inventario | 3485 (±1%) | 3485 | PASA |
| paso2 | curvas de estrellas con TOI | 6185 (±1%) | 6185 | PASA |
| paso3 | tic único | 19485 | 19485 | PASA |
| paso3 | todo tic con TOI del inventario presente | 3485 presentes | faltan 0 | PASA |
| paso3 | sector_elegido es real para la estrella | 0 | 0 | PASA |
| paso3 | sin TOI por sector <= N_SIN_TOI_POR_SECTOR | 1000 | 1000 | PASA |
| paso4 | lotes de <= 1000 | <= 1000 | 975 | PASA |
| paso4 | IDs pedidos vs recibidos | 19485 | 19485 (faltan 0) | PASA |
| paso4 | sin IDs repetidos entre lotes | 0 | 0 | PASA |
| paso4 | drop_duplicates('ID') no elimina nada | 0 | 0 | PASA |
| paso4 | columnas exactas | ['ID', 'Tmag', 'rad', 'mass', 'Teff', 'logg'] | ['ID', 'Tmag', 'rad', 'mass', 'Teff', 'logg'] | PASA |
| paso4 | sin lotes sobrantes en la carpeta | 0 | 0 | PASA |
| paso5 | len() sin cambios tras los merges | 19485 | 19485 | PASA |
| paso5 | tic único y sin columnas _x/_y | sí | sí | PASA |
| paso5 | n_toi > 0 == tiene_toi | 0 | 0 | PASA |
| paso5 | nulos Tmag | ~0 % | 0 (0.00 %) | PASA |
| paso5 | nulos rad | S1: 6.3 % | 3269 (16.78 %) | AVISO |
| paso5 | nulos Teff | S1: 4.5 % | 2879 (14.78 %) | AVISO |
| paso5 | nulos mass | S1: 24.7 % | 6197 (31.80 %) | AVISO |
| paso5 | nulos logg | S1: 24.7 % | 6197 (31.80 %) | AVISO |
| paso5 | mass y logg faltan juntas | 0 | 0 | PASA |
| paso5 | /Tmag TIC - st_tmag TOI/ (mediana; máx) | mediana < 0,05 | 0.0000; 5.953 | PASA |
| paso5 | estrellas con /Tmag TIC - st_tmag/ > 0,5 | informativo | 7: [238012337, 342449055, 357896777, 384244834, 390444761, 395514100, 461136782] | PASA |
| paso6 | tamaños exactos (total; toi_real; sin_toi) | 5000; 200; 4800 | 5000; 200; 4800 | PASA |
| paso6 | sin tic repetidos | 0 | 0 | PASA |
| paso6 | toi_real ∩ resto = ∅ | 0 | 0 | PASA |
| paso6 | resto sin TOI; toi_real con TOI | sí | sí | PASA |
| paso6 | tamaños de etapas | {'depuracion': 200, 'prototipo': 2000, 'final': 5000} | {'depuracion': 200, 'prototipo': 2000, 'final': 5000} | PASA |
| paso6 | depuracion ⊂ prototipo ⊂ final | sí | sí | PASA |
| paso6 | toi_real solo con clases limpias | ['CP', 'KP', 'PC', 'APC'] | ['APC', 'CP', 'KP', 'PC'] | PASA |
| paso6 | estratos Tmag no vacíos (sin_toi) | 5 | {'(9,10]': 960, '(10,11]': 960, '(11,12]': 960, '(12,13]': 960, '(0,9]': 960} | PASA |
| paso6 | reparto igualado entre estratos (sin_toi) | máx - mín <= 1 | 0 | PASA |
| paso6 | estratos Tmag no vacíos (toi_real) | 5 | {'(10,11]': 40, '(12,13]': 40, '(11,12]': 40, '(9,10]': 40, '(0,9]': 40} | PASA |
| paso6 | reparto igualado entre estratos (toi_real) | máx - mín <= 1 | 0 | PASA |
| paso6 | todos los sectores representados | 16 | 16 | PASA |
| paso7_prueba | 20 archivos descargados y validados | 20 | 20 ok, 0 errores | PASA |
| paso7_prueba | tamaño medio (MB) | ≈2,04 (±15 %) | 1.894 | PASA |
| paso7_prueba | extrapolación a 5.000 | informativo | 17 min, 9.5 GB (0.20 s/archivo, 4 en paralelo) | PASA |
| paso7_depuracion | filas ok de la etapa | 200 | 200 | PASA |
| paso7_depuracion | archivos en disco == filas ok | 200 | 200 | PASA |
| paso7_depuracion | sin huérfanos | 0 | 0 | PASA |
| paso7_depuracion | sin .part | 0 | 0 | PASA |
| paso7_depuracion | tamaño medio (MB) | ≈2,04 (±15 %) | 1.983 | PASA |
| paso7_depuracion | errores de descarga | 0 | 0 | PASA |
| paso7_prototipo | filas ok de la etapa | 2000 | 2000 | PASA |
| paso7_prototipo | archivos en disco == filas ok | 2000 | 2000 | PASA |
| paso7_prototipo | sin huérfanos | 0 | 0 | PASA |
| paso7_prototipo | sin .part | 0 | 0 | PASA |
| paso7_prototipo | tamaño medio (MB) | ≈2,04 (±15 %) | 1.987 | PASA |
| paso7_prototipo | errores de descarga | 0 | 0 | PASA |
| paso7_final | filas ok de la etapa | 5000 | 5000 | PASA |
| paso7_final | archivos en disco == filas ok | 5000 | 5000 | PASA |
| paso7_final | sin huérfanos | 0 | 0 | PASA |
| paso7_final | sin .part | 0 | 0 | PASA |
| paso7_final | tamaño medio (MB) | ≈2,04 (±15 %) | 1.987 | PASA |
| paso7_final | errores de descarga | 0 | 0 | PASA |
| paso8 | todas las curvas de la muestra descargadas | 5000 | 5000 | PASA |
| paso8 | curvas sin puntos válidos | 0 | 0 | PASA |
| paso8 | cada tic en exactamente un conjunto | 5000 | 5000 | PASA |
| paso8 | proporción entrenamiento | 60% ±1 punto | 60.00% (2880) | PASA |
| paso8 | proporción validacion | 15% ±1 punto | 15.00% (720) | PASA |
| paso8 | proporción calibracion | 15% ±1 punto | 15.00% (720) | PASA |
| paso8 | proporción prueba | 10% ±1 punto | 10.00% (480) | PASA |
| paso8 | calibración >= 600 | >= 600 | 720 | PASA |
| paso8 | prueba >= 150 por estrato de variabilidad | >= 150 | {'media': 160, 'baja': 160, 'alta': 160} | PASA |
| paso8 | sin TOI en entrenamiento/validación/calibración/prueba | 0 | 0 | PASA |

## TOI con clasificación mixta (61 estrellas)

| clasificaciones | estrellas | tic |
| --- | --- | --- |
| APC,CP | 2 | 119292328 354518617 |
| APC,FP | 1 | 95122849 |
| APC,PC | 1 | 396720998 |
| CP,FA | 3 | 29781292 150151262 404518509 |
| CP,FP | 2 | 207468071 441738827 |
| CP,KP | 7 | 73228647 127530399 233602827 251848941 349488688 350293646 364186197 |
| CP,PC | 33 | 10837041 34077285 85293053 120826158 141186075 149349867 160045097 198241702 219175972 224298134 234345288 235678745 271596225 288631580 289164482 300710077 306263608 307849973 321669174 329148988 333473672 345143460 350618622 356867115 391903064 393546540 397362481 407126408 408636441 431810418 441739020 459837008 468979441 |
| FA,PC | 4 | 72668830 153949511 161477033 441798995 |
| FP,PC | 5 | 17129975 64837857 142087638 231721005 309257814 |
| KP,PC | 3 | 54002556 388909695 443616612 |

## Nulos del TIC (19485 candidatos)

| columna | nulos | % | nulos en la muestra |
| --- | --- | --- | --- |
| Tmag | 0 | 0.00 | 0 (0.00 %) |
| rad | 3269 | 16.78 | 280 (5.60 %) |
| mass | 6197 | 31.80 | 1092 (21.84 %) |
| Teff | 2879 | 14.78 | 187 (3.74 %) |
| logg | 6197 | 31.80 | 1092 (21.84 %) |

## Descarga

Prueba de 20 archivos: 4.1 s, 1.89 MB de media. Extrapolación a 5000: 17 min, 9.5 GB.

Estados: {'ok': 5000}.

Sin errores de descarga.

## Decisiones provisionales (revisar)

- CORTE_TMAG = 13 (Tmag <= corte), aplicado a toda la muestra, también a toi_real.

- Estratos de magnitud [0, 9, 10, 11, 12, 13], intervalos (a, b]; reparto igualado entre estratos.

- N_TOI_REAL = 200, igualado por magnitud y solo con clasificación única ['CP', 'KP', 'PC', 'APC'] (sin FP, FA ni mixtas).

- Terciles de variabilidad calculados con las estrellas sin TOI y aplicados también a toi_real.
