"""Fase B: selección de fulguraciones, validación con inyecciones y escalado por etapas."""

import importlib.metadata as metadata
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from tess.acquisition import config, download
from tess.injection import transit

from . import classic, clean

LIMPIAS = config.INTERIM / "limpias"
CLASICA = config.INTERIM / "clasica"
FILTROS, SIGMAS, EXTENSIONES = ["ambos", "mediana", "savgol"], [3, 4, 5, 6], [5, 10, 20, 30]
AMPLITUDES, CAIDAS_MIN = [10, 20, 50], [4, 8, 16]
DURACIONES_H = [0.5, 1, 2, 4, 8, 12]
PROFUNDIDADES_PPM = [500, 1000, 2500, 5000, 10000, 25000]
BANDERAS = ["f_nan_tiempo", "f_nan_flujo", "f_calidad", "f_busqueda_excluida", "f_discontinuidad",
            "f_segmento_corto", "f_rampa", "f_fulguracion"]


def muestra(etapa: str) -> pd.DataFrame:
    """Estrellas de la etapa (anidadas) con su archivo FITS."""
    cfg = config.leer_config()
    est = pd.read_csv(config.MANIFESTS / "estrellas.csv")
    est = est[est.orden < cfg["ETAPAS"][etapa]].sort_values("orden")
    man = pd.read_csv(download.DESCARGAS)[["tic", "sector", "archivo"]]
    return est[["tic", "conjunto", "variabilidad"]].merge(man, on="tic", how="left", validate="1:1")


def leer(archivo: str) -> pd.DataFrame:
    return clean.leer_curva(config.CURVAS / archivo)


def inyectar_fulguraciones(crudo: pd.DataFrame, tic: int):
    """Suma 9 fulguraciones sintéticas. Devuelve (curva, [(filas_pico, filas_sobre_el_ruido)])."""
    base = clean.normalizar(clean.marcar(crudo))
    pos = np.flatnonzero(clean.valido(base).to_numpy())
    cad, flujo = base.cadenceno.to_numpy()[pos], base.flux_ppm.to_numpy()[pos]
    ruido = 1.4826 * np.median(np.abs(np.diff(flujo)[np.diff(cad) == 1])) / np.sqrt(2)  # punto a punto
    # picos posibles: con 90 cadencias válidas seguidas por delante
    libres = np.flatnonzero(cad[90:] - cad[:-90] == 90)
    rng = np.random.default_rng([clean.SEMILLA, int(tic), 1])
    flux = crudo.flux.to_numpy().copy()
    fulg, usados = [], []
    for amp in AMPLITUDES:
        for caida in CAIDAS_MIN:
            candidatos = [i for i in rng.permutation(libres)[:200] if all(abs(i - u) > 200 for u in usados)]
            i = candidatos[0]
            usados.append(i)
            perfil = amp * np.exp(-np.arange(90) * 2 / caida)   # en unidades de ruido
            filas = pos[i:i + 90]
            flux[filas] *= 1 + perfil * ruido * 1e-6
            flux[pos[i - 1]] *= 1 + 0.5 * amp * ruido * 1e-6  # subida
            fulg.append((filas[:3], filas[perfil > 1]))
    return crudo.assign(flux=flux), fulg


def _fulg_una(tarea: tuple) -> list:
    """Todas las configuraciones sobre una curva: recuperación, cobertura y filas marcadas sin inyectar."""
    tic, archivo, configuraciones = tarea
    crudo = leer(archivo)
    inyectada, fulg = inyectar_fulguraciones(crudo, tic)
    res_filas, cache = [], {}
    omitida = clean.amplitud(clean.normalizar(clean.marcar(crudo))) > clean.PARAMS["FULG_AMPLITUD_MAX"]
    for filtro, k, ext in configuraciones:
        p = {**clean.PARAMS, "FULG_FILTRO": filtro, "FULG_SIGMA": k, "FULG_EXTENSION": ext}
        if filtro not in cache:
            cache[filtro] = []
            for c in (crudo, inyectada):
                df = clean.normalizar(clean.marcar(c))
                pos, res, ruido = clean.residuo_paso_alto(df, p)
                cache[filtro].append((pos, res, ruido, df.cadenceno.to_numpy()[pos], len(df)))
        marcas = []
        for pos, res, ruido, cad, n in cache[filtro]:
            m = np.zeros(n, dtype=bool)
            m[pos[clean.marcar_picos(res, ruido, cad, p)]] = True
            marcas.append(m)
        limpia, con = marcas
        res_filas.append({"tic": tic, "filtro": filtro, "sigma": k, "extension": ext,
                          "recuperadas": sum(bool(con[pico].any()) for pico, _ in fulg), "inyectadas": len(fulg),
                          "cubiertos": sum(int(con[c].sum()) for _, c in fulg), "puntos": sum(len(c) for _, c in fulg),
                          "marcadas": 0 if omitida else int(limpia.sum()), "filas": len(limpia), "omitida": omitida})
    return res_filas


def medir_fulguraciones(m: pd.DataFrame, configuraciones: list):
    """(detalle por curva, resumen por configuración con PASA)."""
    with ProcessPoolExecutor() as pool:
        d = pd.DataFrame([f for fs in pool.map(_fulg_una, [(r.tic, r.archivo, configuraciones)
                                                           for r in m.itertuples()]) for f in fs])
    d["frac"] = d.marcadas / d.filas
    print("estrellas omitidas por pulsantes:", sorted(d.tic[d.omitida].unique().tolist()))
    g = d[~d.omitida].groupby(["filtro", "sigma", "extension"]).agg(
        recuperadas=("recuperadas", "sum"), inyectadas=("inyectadas", "sum"), cubiertos=("cubiertos", "sum"),
        puntos=("puntos", "sum"), max_frac=("frac", "max"), estrellas_sobre=("frac", lambda f: int((f >= 0.01).sum())))
    g["recuperacion"] = g.recuperadas / g.inyectadas
    g["cobertura"] = g.cubiertos / g.puntos
    g["pasa"] = (g.recuperacion >= 0.9) & (g.cobertura >= 0.85) & (g.max_frac < 0.01)
    return d, g[["recuperacion", "cobertura", "max_frac", "estrellas_sobre", "pasa"]].reset_index()


def elegir_fulguraciones():
    """Regla v2 con los umbrales v3, SOLO con las curvas de entrenamiento de la depuración."""
    m = muestra("depuracion")
    todas = [(f, k, e) for f in FILTROS for k in SIGMAS for e in EXTENSIONES]
    _, g = medir_fulguraciones(m[m.conjunto == "entrenamiento"], todas)
    validas = g[g.pasa].sort_values(["sigma", "extension", "filtro"], ascending=[False, True, True])
    return g, (validas.iloc[0].to_dict() if len(validas) else None)


def _inyectar(tarea: tuple) -> list:
    """Todas las inyecciones de una curva: una lejos de huecos y otra cerca por celda."""
    tic, conjunto, archivo = tarea
    crudo = leer(archivo)
    base = clean.limpiar(crudo)
    ok = ~(base.f_nan_tiempo | base.f_nan_flujo | base.f_calidad)
    t, seg = base.time[ok].to_numpy(), base.segmento[ok].to_numpy()
    bordes = base[ok].groupby("segmento").time.agg(["min", "max"]).to_numpy().ravel()
    dist = np.min(np.abs(t[:, None] - bordes[None, :]), axis=1)
    planos = {w: classic.aplanar(base, w) for w in classic.VENTANAS_DIAS}
    rng = np.random.default_rng([clean.SEMILLA, int(tic)])
    filas = []
    for dur in DURACIONES_H:
        for prof in PROFUNDIDADES_PPM:
            margen = dur / 48 + 0.1
            for estrato, candidatos in (("lejos", t[dist > margen]), ("cerca", t[dist <= margen])):
                if not len(candidatos):
                    continue
                t0 = rng.choice(candidatos)
                m = transit.modelo(crudo.time.to_numpy(), t0, dur, prof)
                inyectada = crudo.copy()
                inyectada["flux"] = crudo.flux * m
                df = clean.limpiar(inyectada)
                dentro = (m < 1) & ok.to_numpy()
                fondo = dentro & (1 - m > 0.5 * prof * 1e-6)
                fila = {"tic": tic, "conjunto": conjunto, "estrato": estrato, "duracion_h": dur,
                        "profundidad_ppm": prof, "en_transito": int(dentro.sum()),
                        "fulguracion": int(df.f_fulguracion[dentro].sum()),
                        "rampa_o_corto": int((df.f_rampa | df.f_segmento_corto)[dentro].sum()),
                        "marcados": int((df.f_fulguracion | df.f_rampa | df.f_segmento_corto)[dentro].sum()),
                        "fulg_nuevas_fuera": int((df.f_fulguracion & ~base.f_fulguracion & ~dentro).sum())}
                segmentos = np.unique(base.segmento[fondo])
                for w in classic.VENTANAS_DIAS:
                    dif = (classic.aplanar(df, w, segmentos[segmentos >= 0]) - planos[w])[fondo] / 1e6
                    r = dif / (m[fondo] - 1)
                    r = r[np.isfinite(r)]
                    fila[f"ret_{w:g}"] = float(np.median(r)) if len(r) else np.nan
                filas.append(fila)
    return filas


def confirmacion() -> pd.DataFrame:
    """Curvas de validación del prototipo que no están en depuración (nunca medidas)."""
    m = muestra("prototipo")
    return m[(m.conjunto == "validacion") & ~m.tic.isin(muestra("depuracion").tic)]


def validar(m: pd.DataFrame = None, nombre: str = "inyecciones") -> pd.DataFrame:
    """Paso 9 (por defecto, sobre las 200 curvas de depuración)."""
    m = muestra("depuracion") if m is None else m
    with ProcessPoolExecutor() as pool:
        filas = [f for fs in pool.map(_inyectar, zip(m.tic, m.conjunto, m.archivo)) for f in fs]
    res = pd.DataFrame(filas)
    res.to_csv(config.INTERIM / f"{nombre}.csv", index=False)
    return res


def _procesar(tarea: tuple) -> dict:
    """Limpia una curva, escribe sus dos npz y devuelve embudo, comprobaciones y hashes."""
    tic, sector, archivo = tarea
    crudo = leer(archivo)
    df = clean.limpiar(crudo)
    pulsante = clean.amplitud(df) > clean.PARAMS["FULG_AMPLITUD_MAX"]
    meta = {"amplitud": clean.amplitud(df), "fulguraciones_omitidas": pulsante, "tic": int(tic), "sector": int(sector), "archivo": archivo, "semilla": clean.SEMILLA,
            "params": clean.PARAMS, "hash_config": clean.hash_config(),
            "versiones": {p: metadata.version(p) for p in ("numpy", "pandas", "astropy", "wotan")}}
    columnas = ["cadenceno", "time", "flux_ppm", "flux_err_ppm", "quality", "segmento",
                "t_desde_inicio", "t_hasta_fin", *BANDERAS]
    sha = clean.guardar_npz(LIMPIAS / f"{tic}.npz", {c: df[c].to_numpy() for c in columnas}, meta)
    planos = {f"flux_ppm_{w:g}d": classic.aplanar(df, w) for w in classic.VENTANAS_DIAS}
    sha_clasica = clean.guardar_npz(CLASICA / f"{tic}.npz", {"cadenceno": df.cadenceno.to_numpy(), **planos}, meta)
    # la mediana se comprueba sobre las filas con las que se calculó (antes de las fulguraciones)
    bueno = clean.valido(df.drop(columns="f_fulguracion"))
    med = df.flux_ppm[bueno].groupby(df.segmento[bueno]).median().abs().max()
    return {"tic": tic, "amplitud": meta["amplitud"], "omitida": pulsante, **clean.embudo(df), "filas_fits": len(crudo), "filas_salida": len(df),
            "max_mediana_ppm": float(med), "sha": sha, "sha_clasica": sha_clasica}


def procesar_etapa(etapa: str) -> pd.DataFrame:
    m = muestra(etapa)
    with ProcessPoolExecutor() as pool:
        filas = list(pool.map(_procesar, zip(m.tic, m.sector, m.archivo), chunksize=4))
    return m[["tic", "conjunto", "variabilidad"]].merge(pd.DataFrame(filas), on="tic", validate="1:1")
