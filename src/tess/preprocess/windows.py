"""Fase C: agrupación a 10 min, escala por estrella y ventanas de longitud fija."""

import numpy as np

PARAMS = {
    "CADENCIAS_GRUPO": 5,    # 10 min
    "MIN_CADENCIAS": 3,
    "VENTANA": 432,          # 3 d
    "PASO": 216,             # 1,5 d
    "FRAC_VALIDA": 0.90,
    "PERCENTIL_RECORTE": 99.9,
}
BANDERAS_INVALIDAS = ["f_nan_tiempo", "f_nan_flujo", "f_calidad", "f_segmento_corto", "f_rampa", "f_fulguracion"]


def filas_validas(d) -> np.ndarray:
    return ~np.logical_or.reduce([np.asarray(d[b]) for b in BANDERAS_INVALIDAS])


def agrupar(d, flujo=None, params: dict = PARAMS) -> list:
    """Por segmento: grupos de 10 min (media de las cadencias válidas). `flujo` sustituye a flux_ppm."""
    flujo = np.asarray(d["flux_ppm"] if flujo is None else flujo)
    cad, seg, t = np.asarray(d["cadenceno"]), np.asarray(d["segmento"]), np.asarray(d["time"])
    bueno = filas_validas(d)
    n_g = params["CADENCIAS_GRUPO"]
    res = []
    for s in np.unique(seg[bueno]):
        m = np.flatnonzero(bueno & (seg == s))
        k = (cad[m] - cad[m[0]]) // n_g
        cuenta = np.bincount(k)
        valido = cuenta >= params["MIN_CADENCIAS"]
        suma = np.bincount(k, weights=flujo[m])
        res.append({"segmento": int(s), "t0": float(t[m[0]]), "filas": m, "grupo": k, "cuenta": cuenta,
                    "valido": valido, "flujo": np.where(valido, suma / np.maximum(cuenta, 1), 0.0)})
    return res


def _mad(x) -> float:
    return float(1.4826 * np.median(np.abs(x - np.median(x)))) if len(x) else np.nan


def escalas(grupos: list) -> tuple:
    """(a) ruido punto a punto y (b) desviación robusta del flujo completo, en ppm."""
    dif = [np.diff(g["flujo"])[g["valido"][1:] & g["valido"][:-1]] for g in grupos]
    todo = [g["flujo"][g["valido"]] for g in grupos]
    return _mad(np.concatenate(dif)) / np.sqrt(2), _mad(np.concatenate(todo))


def ventanas(grupos: list, sigma: float, recorte: float, params: dict = PARAMS):
    """(array n x 2 x VENTANA float32, info por ventana). Canales: flujo escalado y máscara."""
    largo, paso = params["VENTANA"], params["PASO"]
    datos, info = [], []
    for g in grupos:
        n = len(g["flujo"])
        for ini in range(0, n, paso):
            fin = min(ini + largo, n)
            mascara = np.zeros(largo, dtype=bool)
            mascara[:fin - ini] = g["valido"][ini:fin]
            if mascara.mean() < params["FRAC_VALIDA"]:
                continue
            x = np.zeros(largo)
            x[:fin - ini] = np.minimum(g["flujo"][ini:fin] / sigma, recorte)  # solo se recorta hacia arriba
            x[~mascara] = 0
            datos.append(np.stack([x, mascara]).astype("float32"))
            info.append({"segmento": g["segmento"], "grupo_inicial": ini, "t_inicio": g["t0"] + ini / 144,
                         "frac_valida": float(mascara.mean()), "cerca_hueco": bool(ini == 0 or ini + largo >= n)})
    return (np.stack(datos) if datos else np.empty((0, 2, largo), "float32")), info


def cobertura(grupos: list, info: list, params: dict = PARAMS) -> tuple:
    """(cadencias válidas cubiertas, cadencias válidas)."""
    cubiertas = total = 0
    for g in grupos:
        dentro = np.zeros(len(g["flujo"]), dtype=bool)
        for i in info:
            if i["segmento"] == g["segmento"]:
                dentro[i["grupo_inicial"]:i["grupo_inicial"] + params["VENTANA"]] = True
        cubiertas += int(g["cuenta"][dentro & g["valido"]].sum())
        total += int(g["cuenta"].sum())
    return cubiertas, total
