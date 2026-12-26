"""Paso 8: variabilidad por estrella y partición fija por TIC."""

import lightkurve as lk
import numpy as np
import pandas as pd

from . import config, download, sample, stars, util

VARIABILIDAD = config.INTERIM / "variabilidad.csv"
PARTICION_CSV = config.MANIFESTS / "particion.csv"
NIVELES = ["baja", "media", "alta"]


def medir_curva(ruta) -> tuple:
    """(dispersión robusta MAD·1,4826 del flujo normalizado, fracción de puntos válidos)."""
    curva = lk.read(ruta, quality_bitmask="default", flux_column="pdcsap_flux")
    flujo = np.asarray(curva.flux.value, dtype=float)
    flujo = flujo[np.isfinite(flujo)]
    total = lk.read(ruta, quality_bitmask="none").flux.shape[0]
    if len(flujo) == 0:
        return np.nan, 0.0
    flujo = flujo / np.median(flujo)
    return 1.4826 * np.median(np.abs(flujo - np.median(flujo))), len(flujo) / total


def terciles(df: pd.DataFrame) -> pd.Series:
    """Terciles de dispersión dentro de cada estrato de Tmag (calculados sobre sin_toi)."""
    res = pd.Series(None, index=df.index, dtype=object)
    for _, g in df.groupby("estrato_tmag"):
        q1, q2 = g.dispersion[g.grupo == "sin_toi"].quantile([1 / 3, 2 / 3])
        res[g.index] = np.select([g.dispersion <= q1, g.dispersion <= q2], NIVELES[:2], NIVELES[2])
    res[df.dispersion.isna()] = None
    return res


def particionar(df: pd.DataFrame, proporciones: dict, semilla: int) -> pd.Series:
    """Conjunto de cada estrella; toi_real forma su propio conjunto."""
    df = df.sort_values("tic")
    res = pd.Series("toi_real", index=df.index, dtype=object)
    rng = np.random.default_rng(semilla)
    base = df[df.grupo != "toi_real"]
    nombres = list(proporciones)
    acumulado = np.zeros(len(nombres))
    total = 0
    for _, g in base.groupby(["estrato_tmag", "variabilidad"], dropna=False, sort=True):
        total += len(g)
        # reparto acumulado: el redondeo no se arrastra entre estratos
        meta = np.array([proporciones[n] for n in nombres]) * total
        falta = meta - acumulado
        k = np.floor(np.maximum(falta, 0)).astype(int)
        while k.sum() > len(g):
            k[np.argmax(k - falta)] -= 1
        for i in np.argsort(-(falta - k), kind="stable")[: len(g) - k.sum()]:
            k[i] += 1
        acumulado += k
        res[rng.permutation(g.index.to_numpy())] = np.repeat(nombres, k)
    return res


def paso8() -> pd.DataFrame:
    cfg = config.leer_config()
    v = util.Verificaciones("paso8")
    est = util.leer_csv(stars.ESTRELLAS)
    est = est.drop(columns=[c for c in ["dispersion", "frac_validos", "variabilidad", "conjunto"] if c in est])
    man = util.leer_csv(download.DESCARGAS)
    ok = man[man.estado == "ok"]
    m = sample.en_etapa(est, cfg, "final")
    v.add("todas las curvas de la muestra descargadas", len(m), int(m.tic.isin(ok.tic).sum()), m.tic.isin(ok.tic).all())
    if not m.tic.isin(ok.tic).all():
        v.cerrar()

    cache = util.leer_csv(VARIABILIDAD) if VARIABILIDAD.exists() else pd.DataFrame(
        columns=["tic", "dispersion", "frac_validos"])
    hechas = set(cache.tic)
    nuevas = [(r.tic, *medir_curva(config.CURVAS / r.archivo)) for r in ok.itertuples() if r.tic not in hechas]
    if nuevas:
        nuevas = pd.DataFrame(nuevas, columns=cache.columns)
        cache = nuevas if cache.empty else pd.concat([cache, nuevas], ignore_index=True)
        cache = cache.astype({"tic": "int64"}).sort_values("tic", ignore_index=True)
        util.guardar_csv(cache, VARIABILIDAD)
    est = util.merge_izquierdo(est, cache.astype({"tic": "int64"}))
    en = est.grupo.notna()
    sin_disp = int(est[en].dispersion.isna().sum())
    v.add("curvas sin puntos válidos", 0, sin_disp, sin_disp == 0)
    est["variabilidad"] = None
    est.loc[en, "variabilidad"] = terciles(est[en])

    # los criterios quedan escritos antes de asignar y antes de cualquier modelo
    cfg["CRITERIOS_PARTICION"] = {
        "semilla": cfg["SEMILLA"], "proporciones": cfg["PARTICION"], "llave": "tic",
        "estratos": "estrato_tmag x tercil de MAD*1.4826 (PDCSAP normalizado, máscara default)",
        "toi_real": "conjunto propio, fuera de las cuatro particiones",
    }
    config.guardar_config(cfg)
    est["conjunto"] = None
    est.loc[en, "conjunto"] = particionar(est[en], cfg["PARTICION"], cfg["SEMILLA"])

    asignada = est[en][["tic", "conjunto"]].sort_values("tic", ignore_index=True)
    if PARTICION_CSV.exists():
        igual = util.leer_csv(PARTICION_CSV).equals(asignada)
        v.add("partición igual a la ya fijada", "idéntica", "idéntica" if igual else "distinta", igual)
        if not igual:
            v.cerrar()
    else:
        util.guardar_csv(asignada, PARTICION_CSV)

    m = est[en]
    v.add("cada tic en exactamente un conjunto", len(m), int(m.conjunto.notna().sum()),
          m.tic.is_unique and m.conjunto.notna().all())
    base = m[m.conjunto != "toi_real"]
    for nombre, p in cfg["PARTICION"].items():
        frac = (base.conjunto == nombre).mean()
        v.add(f"proporción {nombre}", f"{p:.0%} ±1 punto", f"{frac:.2%} ({(base.conjunto == nombre).sum()})",
              abs(frac - p) <= 0.01)
    n_cal = int((m.conjunto == "calibracion").sum())
    v.add("calibración >= 600", ">= 600", n_cal, n_cal >= 600, bloqueante=False)
    prueba = base[base.conjunto == "prueba"].variabilidad.value_counts()
    v.add("prueba >= 150 por estrato de variabilidad", ">= 150", prueba.to_dict(),
          len(prueba) == 3 and prueba.min() >= 150, bloqueante=False)
    mal = int((base.n_toi > 0).sum())
    v.add("sin TOI en entrenamiento/validación/calibración/prueba", 0, mal, mal == 0)
    util.guardar_csv(est, stars.ESTRELLAS)
    v.cerrar()
    return est
