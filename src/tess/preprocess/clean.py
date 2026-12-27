"""Fase B, pasos 1 a 7: banderas, normalización, fulguraciones y salida. Nunca se borran filas."""

import hashlib
import io
import json
import os
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from astropy.io import fits
from scipy.signal import savgol_filter

# Parámetros provisionales: se fijan con las curvas de entrenamiento de la depuración.
PARAMS = {
    "BITMASK_CALIDAD": 17087,   # DEFAULT_BITMASK de lightkurve; con PDCSAP 21183 da lo mismo
    "BIT_BUSQUEDA_EXCLUIDA": 8192,  # Planet Search Exclude: solo se marca
    "BIT_DISCONTINUIDAD": 256,      # Discontinuity corrected: solo se marca
    "HUECO_DIAS": 0.5,          # un salto de tiempo mayor parte la curva en segmentos
    "SEGMENTO_MIN_DIAS": 1.0,   # segmentos más cortos se marcan y no se usan
    "RAMPA_INICIO_DIAS": 0.1,   # perfil apilado de 120 curvas: solo el inicio supera 2 sigma (0,05-0,1 d)
    "RAMPA_FIN_DIAS": 0.0,      # ningún intervalo del final supera 2 sigma
    "FULG_VENTANA_DIAS": 0.25,  # ventana del filtro paso alto
    "FULG_RUIDO_DIAS": 1.0,     # ventana del ruido local (MAD móvil)
    "FULG_MIN_PUNTOS": 2,       # puntos seguidos sobre el umbral
    "FULG_FILTRO": "ambos",     # menor residuo de savgol y mediana (ver informe)
    "FULG_SIGMA": 5,
    "FULG_EXTENSION": 20,
    "FULG_AMPLITUD_MAX": 0.20,  # pulsantes: por encima no se buscan fulguraciones
}
SEMILLA = 42

# Orden en que se descuentan las filas en la tabla del embudo.
PASOS_EMBUDO = ["nan_tiempo", "nan_flujo", "calidad", "segmento_corto", "rampa", "fulguracion"]


def leer_curva(ruta: Path) -> pd.DataFrame:
    """Lee la tabla completa del FITS (sin máscara de calidad) y no pierde ninguna fila."""
    with fits.open(ruta) as h:
        d = h[1].data
        df = pd.DataFrame({
            "cadenceno": np.asarray(d["CADENCENO"], dtype="int64"),
            "time": np.asarray(d["TIME"], dtype="float64"),
            "flux": np.asarray(d["PDCSAP_FLUX"], dtype="float64"),
            "flux_err": np.asarray(d["PDCSAP_FLUX_ERR"], dtype="float64"),
            "quality": np.asarray(d["QUALITY"], dtype="int64"),
        })
    return df


def marcar(df: pd.DataFrame, params: dict = PARAMS) -> pd.DataFrame:
    """Añade banderas (True = problema) y el segmento de cada fila. Conserva todas las filas."""
    df = df.copy()
    df["f_nan_tiempo"] = ~np.isfinite(df.time)
    df["f_nan_flujo"] = ~np.isfinite(df.flux)
    df["f_calidad"] = (df.quality & params["BITMASK_CALIDAD"]) > 0
    df["f_busqueda_excluida"] = (df.quality & params["BIT_BUSQUEDA_EXCLUIDA"]) > 0
    df["f_discontinuidad"] = (df.quality & params["BIT_DISCONTINUIDAD"]) > 0

    base = ~(df.f_nan_tiempo | df.f_nan_flujo | df.f_calidad)
    df["segmento"] = -1
    df["t_desde_inicio"] = np.nan
    df["t_hasta_fin"] = np.nan
    df["f_segmento_corto"] = False
    df["f_rampa"] = False
    t = df.time[base].to_numpy()
    if len(t):
        seg = np.concatenate([[0], np.cumsum(np.diff(t) > params["HUECO_DIAS"])])
        s = pd.Series(t, index=df.index[base]).groupby(seg)
        ini, fin = s.transform("min"), s.transform("max")
        df.loc[base, "segmento"] = seg
        df.loc[base, "t_desde_inicio"] = pd.Series(t, index=df.index[base]) - ini
        df.loc[base, "t_hasta_fin"] = fin - pd.Series(t, index=df.index[base])
        df.loc[base, "f_segmento_corto"] = ((fin - ini) < params["SEGMENTO_MIN_DIAS"]).to_numpy()
    df["f_rampa"] = base & ((df.t_desde_inicio < params["RAMPA_INICIO_DIAS"])
                            | (df.t_hasta_fin < params["RAMPA_FIN_DIAS"]))
    return df


def valido(df: pd.DataFrame) -> pd.Series:
    """Filas que sobreviven a todas las banderas del tronco común presentes en `df`."""
    return ~df[[f"f_{p}" for p in PASOS_EMBUDO if f"f_{p}" in df]].any(axis=1)


def embudo(df: pd.DataFrame) -> dict:
    """Filas que quedan tras descontar cada paso en orden (cada fila se cuenta en el primer paso que la marca)."""
    quedan = pd.Series(True, index=df.index)
    res = {"total": len(df)}
    for paso in PASOS_EMBUDO:
        if f"f_{paso}" not in df:
            continue
        quitadas = quedan & df[f"f_{paso}"]
        res[f"quita_{paso}"] = int(quitadas.sum())
        quedan &= ~df[f"f_{paso}"]
    res["quedan"] = int(quedan.sum())
    return res


def normalizar(df: pd.DataFrame) -> pd.DataFrame:
    """flujo/mediana - 1 en ppm, por segmento; la mediana usa solo filas válidas."""
    df = df.drop(columns="f_fulguracion", errors="ignore").copy()
    en = df.segmento >= 0
    mediana = df.flux.where(valido(df)).groupby(df.segmento).transform("median")
    # un segmento corto no tiene filas válidas: se usa la mediana de todas sus filas
    mediana = mediana.fillna(df.flux.groupby(df.segmento).transform("median")).where(en)
    df["flux_ppm"] = (df.flux / mediana - 1) * 1e6
    df["flux_err_ppm"] = df.flux_err / mediana * 1e6
    return df


def tendencia(flujo: np.ndarray, tiempo: np.ndarray, params: dict) -> np.ndarray:
    """Señal lenta de un segmento: mediana móvil, o Savitzky-Golay cúbico que recorta los atípicos."""
    serie = pd.Series(flujo, index=pd.to_datetime(tiempo, unit="D"))
    ventana = int(params["FULG_VENTANA_DIAS"] * 720) + 1   # 720 cadencias de 2 min por día
    if params["FULG_FILTRO"] == "mediana" or len(flujo) < ventana:
        return serie.rolling(pd.Timedelta(days=params["FULG_VENTANA_DIAS"]), center=True).median().to_numpy()
    y = flujo
    for _ in range(3):
        suave = savgol_filter(y, ventana, 3)
        res = flujo - suave
        # recorte simétrico: recortar solo por arriba arrastra el ajuste en los bordes del segmento
        y = np.where(np.abs(res) > 3 * 1.4826 * np.median(np.abs(res)), suave, flujo)
    return savgol_filter(y, ventana, 3)


def residuo_paso_alto(df: pd.DataFrame, params: dict = PARAMS):
    """(posiciones de las filas válidas, residuo sobre la señal lenta, ruido local de cada punto)."""
    pos = np.flatnonzero(valido(df.drop(columns="f_fulguracion", errors="ignore")).to_numpy())
    flujo = df.flux_ppm.to_numpy()[pos]
    if not len(pos):
        return pos, flujo, flujo
    seg, t = df.segmento.to_numpy()[pos], df.time.to_numpy()[pos]
    def restar(filtro):
        res = np.empty(len(pos))
        for s in np.unique(seg):
            m = seg == s
            res[m] = flujo[m] - tendencia(flujo[m], t[m], {**params, "FULG_FILTRO": filtro})
        return res

    ambos = params["FULG_FILTRO"] == "ambos"
    res = restar("savgol" if ambos else params["FULG_FILTRO"])   # el ruido se mide sobre este residuo
    ruido_global = 1.4826 * np.median(np.abs(res - np.median(res)))
    ruido = np.empty(len(pos))
    for s in np.unique(seg):
        m = seg == s
        serie = pd.Series(np.abs(res[m]), index=pd.to_datetime(t[m], unit="D"))
        ruido[m] = 1.4826 * serie.rolling(pd.Timedelta(days=params["FULG_RUIDO_DIAS"]), center=True).median()
    if ambos:  # solo cuenta lo que sobresale de los dos filtros: así no se marca el rebote en un tránsito
        res = np.minimum(res, restar("mediana"))
    return pos, res, np.maximum(ruido, ruido_global)


def eventos(res, cadencia, umbral, min_puntos: int) -> list:
    """Tramos (inicio, fin excluido) de al menos `min_puntos` cadencias seguidas sobre el umbral."""
    alto = np.flatnonzero(res > umbral)
    if not len(alto):
        return []
    cortes = np.flatnonzero((np.diff(alto) > 1) | (np.diff(cadencia[alto]) > 1)) + 1
    return [(g[0], g[-1] + 1) for g in np.split(alto, cortes) if len(g) >= min_puntos]


def marcar_picos(res, ruido, cadencia, params: dict) -> np.ndarray:
    """Picos sobre el umbral más vecinos con residuo positivo (nunca se marca un punto por debajo)."""
    marca = np.zeros(len(res), dtype=bool)
    for i0, i1 in eventos(res, cadencia, params["FULG_SIGMA"] * ruido, params["FULG_MIN_PUNTOS"]):
        marca[i0:i1] = True
        for i, paso in ((i0, -1), (i1 - 1, 1)):
            seguidos = 0   # puntos seguidos bajo cero: un solo punto de ruido no corta la cola
            for _ in range(params["FULG_EXTENSION"]):
                j = i + paso
                if not (0 <= j < len(res)) or abs(cadencia[j] - cadencia[i]) != 1:
                    break
                seguidos = 0 if res[j] > 0 else seguidos + 1
                if seguidos == 2:
                    break
                marca[j] |= res[j] > 0
                i = j
    return marca


def amplitud(df: pd.DataFrame) -> float:
    """Percentil 95 menos percentil 5 del flujo válido normalizado (1 = 100 %)."""
    flujo = df.flux_ppm[valido(df.drop(columns="f_fulguracion", errors="ignore"))]
    return float(np.subtract(*np.percentile(flujo, [95, 5])) / 1e6) if len(flujo) else 0.0


def fulguraciones(df: pd.DataFrame, params: dict = PARAMS) -> pd.DataFrame:
    """Marca las fulguraciones (solo picos hacia arriba). En las pulsantes no marca nada."""
    pos, res, ruido = residuo_paso_alto(df, params)
    marca = marcar_picos(res, ruido, df.cadenceno.to_numpy()[pos], params)
    if amplitud(df) > params["FULG_AMPLITUD_MAX"]:
        marca[:] = False
    df = df.copy()
    df["f_fulguracion"] = False
    df.iloc[pos[marca], df.columns.get_loc("f_fulguracion")] = True
    return df


def limpiar(crudo: pd.DataFrame, params: dict = PARAMS) -> pd.DataFrame:
    """Tronco común completo: banderas, normalización y fulguraciones."""
    return fulguraciones(normalizar(marcar(crudo, params)), params)


def hash_config(params: dict = PARAMS, semilla: int = SEMILLA) -> str:
    texto = json.dumps({"params": params, "semilla": semilla}, sort_keys=True)
    return hashlib.sha256(texto.encode()).hexdigest()[:16]


def guardar_npz(ruta: Path, arrays: dict, meta: dict) -> str:
    """npz comprimido y determinista (fecha fija en el zip). Devuelve el SHA-256 del archivo."""
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as z:
        for nombre, valor in {**arrays, "meta": np.array(json.dumps(meta, sort_keys=True))}.items():
            npy = io.BytesIO()
            np.lib.format.write_array(npy, np.asarray(valor), allow_pickle=False)
            info = zipfile.ZipInfo(nombre + ".npy", date_time=(1980, 1, 1, 0, 0, 0))
            z.writestr(info, npy.getvalue(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=4)
    datos = memoria.getvalue()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_bytes(datos)
    os.replace(tmp, ruta)
    return hashlib.sha256(datos).hexdigest()
