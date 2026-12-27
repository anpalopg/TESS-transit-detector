"""Fase C: escala, ventanas, inyecciones y comprobaciones por etapa."""

import hashlib
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from tess.acquisition import config
from tess.injection import transit

from . import clean, run, windows

ESCALA_JSON = config.PROCESSED / "escala_global.json"
DURACIONES_H, PROFUNDIDADES_PPM = run.DURACIONES_H, run.PROFUNDIDADES_PPM
U_LIMBO, U_VARIACION = (0.3, 0.2), 0.1


def muestra(etapa: str) -> pd.DataFrame:
    """Estrellas de la etapa con los datos que van al manifiesto."""
    cfg = config.leer_config()
    est = pd.read_csv(config.MANIFESTS / "estrellas.csv")
    est = est[est.orden < cfg["ETAPAS"][etapa]]
    part = pd.read_csv(config.MANIFESTS / "particion.csv")
    lim = pd.read_csv(config.MANIFESTS / "limpieza_final.csv")
    lim["fulgurante_1pct"] = lim.quita_fulguracion >= 0.01 * lim.total
    m = est[["tic", "sector_elegido", "variabilidad"]].merge(part, on="tic", validate="1:1")
    m = m.merge(lim[["tic", "amplitud", "omitida", "fulgurante_1pct"]], on="tic", validate="1:1")
    return m.rename(columns={"sector_elegido": "sector", "omitida": "pulsante_omitida"}).sort_values("tic")


def cargar(tic: int) -> dict:
    with np.load(run.LIMPIAS / f"{tic}.npz") as d:
        assert json.loads(str(d["meta"]))["hash_config"] == clean.hash_config()
        return {k: d[k] for k in d.files if k != "meta"}


def _escalados(tic: int) -> tuple:
    grupos = windows.agrupar(cargar(tic))
    a, b = windows.escalas(grupos)
    v = np.concatenate([g["flujo"][g["valido"]] for g in grupos])
    frac = sum(int(g["valido"].sum()) for g in grupos) / sum(len(g["valido"]) for g in grupos)
    return tic, a, b, (v / a).astype("float32"), (v / b).astype("float32"), frac


def decidir_escala():
    """C1 y C2: SOLO con las estrellas de entrenamiento. Aplica la regla D4 y fija el recorte."""
    m = muestra("final")
    m = m[m.conjunto == "entrenamiento"]
    with ProcessPoolExecutor() as pool:
        res = list(pool.map(_escalados, m.tic, chunksize=8))
    info = m.set_index("tic")
    filas, valores = [], {}
    for letra, col in (("a", 3), ("b", 4)):
        x = np.concatenate([r[col] for r in res])
        valores[letra] = x
        for grupo, tics in [("todas", info.index), *[(v, info.index[info.variabilidad == v]) for v in ("baja", "media", "alta")],
                            ("pulsantes", info.index[info.pulsante_omitida]),
                            ("sin fulgurantes >1%", info.index[~info.fulgurante_1pct])]:
            sel = set(tics)
            y = np.concatenate([r[col] for r in res if r[0] in sel])
            filas.append({"escala": letra, "grupo": grupo, "estrellas": len(sel),
                          **{f"p{p:g}": float(np.percentile(y, p)) for p in (0.1, 1, 50, 99, 99.9)},
                          "min": float(y.min()), "max": float(y.max()), "pct_abs_gt_100": float(100 * (np.abs(y) > 100).mean())})
    tabla = pd.DataFrame(filas)
    pct_a = float(100 * (np.abs(valores["a"]) > 100).mean())
    letra = "a" if pct_a <= 1 else "b"
    recorte = float(np.percentile(valores[letra], windows.PARAMS["PERCENTIL_RECORTE"]))
    frac = pd.DataFrame({"tic": [r[0] for r in res], "frac_grupos_validos": [r[5] for r in res]})
    return tabla, {"escala": letra, "pct_abs_gt_100_a": pct_a, "recorte_superior": recorte,
                   "estrellas_entrenamiento": len(res)}, frac


def leer_escala() -> dict:
    return json.loads(ESCALA_JSON.read_text())


def hash_config(escala: dict) -> str:
    texto = json.dumps({"ventanas": windows.PARAMS, "escala": escala, "limpieza": clean.hash_config(),
                        "semilla": clean.SEMILLA}, sort_keys=True)
    return hashlib.sha256(texto.encode()).hexdigest()[:16]


def _curva(tarea: tuple) -> tuple:
    tic, escala = tarea
    grupos = windows.agrupar(cargar(tic))
    a, b = windows.escalas(grupos)
    sigma = a if escala["escala"] == "a" else b
    x, info = windows.ventanas(grupos, sigma, escala["recorte_superior"])
    # inversión: error en sigmas sobre los puntos válidos y no recortados
    por_seg = {g["segmento"]: g for g in grupos}
    error, recortados = 0.0, 0
    for w, i in zip(x, info):
        g = por_seg[i["segmento"]]
        tramo = slice(i["grupo_inicial"], i["grupo_inicial"] + windows.PARAMS["VENTANA"])
        real = g["flujo"][tramo] / sigma
        libre = g["valido"][tramo] & (real <= escala["recorte_superior"])
        recortados += int((g["valido"][tramo] & ~libre).sum())
        if libre.any():
            error = max(error, float(np.abs(w[0, :len(real)][libre] - real[libre]).max()))
    cub, total = windows.cobertura(grupos, info)
    frac = sum(int(g["valido"].sum()) for g in grupos) / sum(len(g["valido"]) for g in grupos)
    resumen = {"tic": tic, "sigma": sigma, "ventanas": len(x), "cubiertas": cub, "cadencias_validas": total,
               "frac_grupos_validos": frac, "error_inversion_sigma": error, "recortados": recortados}
    return x, [{"tic": tic, "sigma": sigma, **i} for i in info], resumen


def procesar_etapa(etapa: str):
    """C3, C4 y C6: un .npy por conjunto y el manifiesto. Devuelve (manifiesto, por curva, hashes)."""
    escala = leer_escala()
    m = muestra(etapa)
    with ProcessPoolExecutor() as pool:
        res = list(pool.map(_curva, [(t, escala) for t in m.tic], chunksize=8))
    carpeta = config.PROCESSED / etapa
    carpeta.mkdir(parents=True, exist_ok=True)
    conjunto = dict(zip(m.tic, m.conjunto))
    manifiesto, hashes = [], {}
    for c in sorted(m.conjunto.unique()):
        sel = [r for r in res if conjunto[r[2]["tic"]] == c]
        x = np.concatenate([r[0] for r in sel])
        np.save(carpeta / f"{c}.npy", x)
        hashes[f"{c}.npy"] = hashlib.sha256((carpeta / f"{c}.npy").read_bytes()).hexdigest()
        filas = pd.DataFrame([f for r in sel for f in r[1]])
        filas.insert(0, "indice", np.arange(len(filas)))
        filas["conjunto"] = c
        filas["finitas"] = np.isfinite(x).all(axis=(1, 2))
        manifiesto.append(filas)
    manifiesto = pd.concat(manifiesto, ignore_index=True)
    manifiesto = manifiesto.merge(m.drop(columns="conjunto"), on="tic", validate="m:1")
    manifiesto["hash_config"] = hash_config(escala)
    manifiesto.to_csv(carpeta / "manifiesto.csv", index=False)
    hashes["manifiesto.csv"] = hashlib.sha256((carpeta / "manifiesto.csv").read_bytes()).hexdigest()
    curvas = pd.DataFrame([r[2] for r in res]).merge(m, on="tic", validate="1:1")
    return manifiesto, curvas, hashes


def _tabla_curva(tarea: tuple) -> list:
    """Parámetros de inyección de una estrella: cada celda lejos y cerca de huecos."""
    tic, conjunto = tarea
    d = cargar(tic)
    bueno = windows.filas_validas(d)
    t, seg = d["time"][bueno], d["segmento"][bueno]
    bordes = np.array([f(t[seg == s]) for s in np.unique(seg) for f in (np.min, np.max)])
    dist = np.min(np.abs(t[:, None] - bordes[None, :]), axis=1)
    rng = np.random.default_rng([clean.SEMILLA, int(tic), 3])
    filas = []
    for dur in DURACIONES_H:
        for prof in PROFUNDIDADES_PPM:
            margen = dur / 48 + 0.1
            for estrato, cand in (("lejos", t[dist > margen]), ("cerca", t[dist <= margen])):
                if len(cand):
                    u = np.array(U_LIMBO) + rng.uniform(-U_VARIACION, U_VARIACION, 2)
                    filas.append({"tic": tic, "conjunto": conjunto, "estrato": estrato, "duracion_h": dur,
                                  "profundidad_ppm": prof, "t0": float(rng.choice(cand)),
                                  "u1": float(u[0]), "u2": float(u[1]), "semilla": clean.SEMILLA})
    return filas


def tabla_inyecciones(etapa: str = "final") -> pd.DataFrame:
    """C5: tabla de parámetros (no se guardan curvas inyectadas)."""
    m = muestra(etapa)
    with ProcessPoolExecutor() as pool:
        filas = [f for fs in pool.map(_tabla_curva, zip(m.tic, m.conjunto), chunksize=8) for f in fs]
    res = pd.DataFrame(filas)
    res.to_csv(config.PROCESSED / "inyecciones.csv", index=False)
    return res


def inyectar(d: dict, fila) -> np.ndarray:
    """flux_ppm con el tránsito de `fila` (multiplicativo, antes de escalar)."""
    modelo = transit.modelo(d["time"], fila.t0, fila.duracion_h, fila.profundidad_ppm, (fila.u1, fila.u2))
    return (1 + d["flux_ppm"] * 1e-6) * modelo * 1e6 - 1e6, modelo


def _retencion(tarea: tuple) -> list:
    tic, filas = tarea
    d = cargar(tic)
    base = windows.agrupar(d)
    res = []
    for fila in filas.itertuples():
        flujo, modelo = inyectar(d, fila)
        con = windows.agrupar(d, flujo)
        deficit = windows.agrupar(d, (modelo - 1) * 1e6)
        dentro = np.abs(d["time"] - fila.t0) <= fila.duracion_h / 48
        r = []
        for b, c, m in zip(base, con, deficit):
            enteros = (np.bincount(b["grupo"], weights=dentro[b["filas"]]) == b["cuenta"]) & b["valido"]
            r.extend((c["flujo"] - b["flujo"])[enteros] / m["flujo"][enteros])
        if r:
            res.append({"tic": tic, "estrato": fila.estrato, "duracion_h": fila.duracion_h,
                        "retencion": float(np.median(r))})
    return res


def comprobacion_implementacion(etapa: str, tabla: pd.DataFrame) -> pd.DataFrame:
    """Criterio 6, solo con curvas de entrenamiento."""
    tics = set(muestra(etapa).query("conjunto == 'entrenamiento'").tic)
    t = tabla[tabla.tic.isin(tics)]
    with ProcessPoolExecutor() as pool:
        return pd.DataFrame([f for fs in pool.map(_retencion, list(t.groupby("tic")), chunksize=4) for f in fs])


def _huecos(tarea):
    """Comprobación independiente del criterio 2: desde los .npz, ningún salto > 0,5 d dentro de una ventana."""
    tic, filas = tarea
    d = cargar(tic)
    base = ~(d["f_nan_tiempo"] | d["f_nan_flujo"] | d["f_calidad"])
    t = d["time"][base]; v = windows.filas_validas(d); tv = d["time"][v]
    malas = 0
    for r in filas.itertuples():
        dentro = tv[(tv >= r.t_inicio - 0.004) & (tv < r.t_inicio + 3 - 0.004) & (d["segmento"][v] == r.segmento)]
        tramo = t[(t >= dentro.min()) & (t <= dentro.max())]
        malas += len(tramo) > 1 and np.diff(tramo).max() > 0.5
    return malas

def comprobar(etapa: str, tabla: pd.DataFrame) -> pd.DataFrame:
    """Ejecuta la etapa dos veces y evalúa los criterios 1 a 7 (el 8 es `uv run pytest`)."""
    man, cur, h1 = procesar_etapa(etapa)
    _, _, h2 = procesar_etapa(etapa)
    with ProcessPoolExecutor() as p:
        cruzan = sum(p.map(_huecos, list(man.groupby("tic")), chunksize=8))
    ret = comprobacion_implementacion(etapa, tabla)
    ent = cur[cur.conjunto == "entrenamiento"]; sin = ent[~ent.fulgurante_1pct]
    cob = ent.cubiertas.sum() / ent.cadencias_validas.sum()
    cob_sin = sin.cubiertas.sum() / sin.cadencias_validas.sum()
    r = ret.groupby("duracion_h").retencion.median()
    fulg = set(cur.tic[cur.fulgurante_1pct]); r_sin = ret[~ret.tic.isin(fulg)].groupby("duracion_h").retencion.median()
    partes = man.groupby("tic").conjunto.nunique().max()
    filas = [
        ("1 cobertura (entrenamiento)", ">= 90 %", f"{100*cob:.2f} % (sin fulgurantes {100*cob_sin:.2f} %)", cob >= 0.9),
        ("2 ventanas que cruzan un hueco", 0, cruzan, cruzan == 0),
        ("2 min fracción válida", ">= 0,90", round(man.frac_valida.min(), 4), man.frac_valida.min() >= 0.9),
        ("3 ventanas no finitas", 0, int((~man.finitas).sum()), man.finitas.all()),
        ("4 archivos con hash distinto", 0, sum(h1[k] != h2[k] for k in h1), h1 == h2),
        ("5 error de inversión (sigma)", "< 0,001", f"{cur.error_inversion_sigma.max():.2e}", cur.error_inversion_sigma.max() < 0.001),
        ("6 implementación: retención mín", ">= 0,99", f"{r.min():.4f} (sin fulgurantes {r_sin.min():.4f})", r.min() >= 0.99),
        ("7 TIC en más de un conjunto", 0, int(partes > 1), partes == 1),
    ]
    tab = pd.DataFrame(filas, columns=["criterio", "esperado", "obtenido", "pasa"])
    tab["pasa"] = np.where(tab.pasa, "PASA", "FALLA")
    tab.to_csv(config.MANIFESTS / f"normalizacion_{etapa}.csv", index=False)
    cur.to_csv(config.MANIFESTS / f"normalizacion_curvas_{etapa}.csv", index=False)
    print(f"{etapa}: {len(cur)} curvas, {len(man)} ventanas")
    return tab
