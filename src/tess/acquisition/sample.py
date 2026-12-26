"""Paso 6: muestra, grupos y etapas anidadas."""

import numpy as np
import pandas as pd

from . import config, stars, util

CORTES_TABLA = [5, 10, 11, 12, 13, 14]
NUEVAS = ["estrato_tmag", "grupo", "etapa", "orden"]


def repartir(tamanos: pd.Series, n: int) -> pd.Series:
    """Reparto igualado de `n` entre estratos; el sobrante va a los primeros estratos."""
    cuota = pd.Series(n // len(tamanos), index=tamanos.index)
    cuota.iloc[: n % len(tamanos)] += 1
    corto = cuota[cuota > tamanos]
    if len(corto):
        raise util.VerificacionFallida(f"estratos con menos estrellas que su cuota: {corto.to_dict()}")
    return cuota


def muestrear_estratificado(df: pd.DataFrame, columnas: list, n: int, rng) -> pd.DataFrame:
    """Muestra `n` filas repartidas por igual entre los estratos."""
    df = df.sort_values("tic")
    clave = df[columnas].astype(str).agg("|".join, axis=1)
    cuotas = repartir(clave.value_counts().sort_index(), n)
    partes = []
    for estrato, k in cuotas.items():
        sub = df[clave == estrato]
        partes.append(sub.iloc[np.sort(rng.choice(len(sub), size=k, replace=False))])
    return pd.concat(partes)


def estrato_magnitud(tmag: pd.Series, bordes: list) -> pd.Series:
    """Intervalos (a, b]; fuera de rango o sin Tmag queda nulo."""
    etiquetas = [f"({a},{b}]" for a, b in zip(bordes[:-1], bordes[1:])]
    return pd.cut(tmag, bordes, labels=etiquetas).astype(object)


def construir_muestra(est: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Añade estrato_tmag, grupo, etapa y orden."""
    est = est.drop(columns=[c for c in NUEVAS if c in est.columns]).sort_values("tic", ignore_index=True)
    est["estrato_tmag"] = estrato_magnitud(est.Tmag, cfg["BORDES_TMAG"])
    elegibles = est[(est.Tmag <= cfg["CORTE_TMAG"]) & est.estrato_tmag.notna()]
    rng = np.random.default_rng(cfg["SEMILLA"])
    limpias = elegibles[elegibles.clasificaciones.isin(cfg["CLASES_TOI_REAL"])]
    reales = muestrear_estratificado(limpias, ["estrato_tmag"], cfg["N_TOI_REAL"], rng)
    resto = muestrear_estratificado(elegibles[elegibles.n_toi == 0], ["estrato_tmag"],
                                    cfg["N_FINAL"] - cfg["N_TOI_REAL"], rng)
    est["grupo"] = None
    est.loc[reales.index, "grupo"] = "toi_real"
    est.loc[resto.index, "grupo"] = "sin_toi"

    muestra = est.index[est.grupo.notna()].to_numpy()
    orden = pd.Series(rng.permutation(len(muestra)), index=muestra)
    est["orden"] = orden.reindex(est.index).astype("Int64")
    etapa = pd.Series(None, index=est.index, dtype=object)
    for nombre, tam in sorted(cfg["ETAPAS"].items(), key=lambda kv: -kv[1]):
        etapa[(est.orden < tam).fillna(False).astype(bool)] = nombre
    est["etapa"] = etapa
    return est


def en_etapa(est: pd.DataFrame, cfg: dict, etapa: str) -> pd.DataFrame:
    """Estrellas de una etapa (anidadas), en el orden fijado."""
    sel = est[est.orden.notna() & (est.orden < cfg["ETAPAS"][etapa])]
    return sel.sort_values("orden")


def paso6() -> pd.DataFrame:
    cfg = config.leer_config()
    v = util.Verificaciones("paso6")
    est = util.leer_csv(stars.ESTRELLAS)
    cortes = pd.DataFrame({
        "corte_Tmag": CORTES_TABLA,
        "estrellas": [(est.Tmag <= c).sum() for c in CORTES_TABLA],
        "con_toi": [((est.Tmag <= c) & (est.n_toi > 0)).sum() for c in CORTES_TABLA],
    })
    print(cortes.to_string(index=False))
    util.guardar_csv(cortes, config.MANIFESTS / "cortes_tmag.csv")

    est = construir_muestra(est, cfg)
    m = est[est.grupo.notna()]
    reales, resto = m[m.grupo == "toi_real"], m[m.grupo == "sin_toi"]
    n_resto = cfg["N_FINAL"] - cfg["N_TOI_REAL"]
    v.add("tamaños exactos (total; toi_real; sin_toi)", f"{cfg['N_FINAL']}; {cfg['N_TOI_REAL']}; {n_resto}",
          f"{len(m)}; {len(reales)}; {len(resto)}",
          (len(m), len(reales), len(resto)) == (cfg["N_FINAL"], cfg["N_TOI_REAL"], n_resto))
    v.add("sin tic repetidos", 0, int(m.tic.duplicated().sum()), m.tic.is_unique)
    v.add("toi_real ∩ resto = ∅", 0, len(set(reales.tic) & set(resto.tic)), not set(reales.tic) & set(resto.tic))
    v.add("resto sin TOI; toi_real con TOI", "sí", "sí", (resto.n_toi == 0).all() and (reales.n_toi > 0).all())
    conjuntos = {e: set(en_etapa(est, cfg, e).tic) for e in cfg["ETAPAS"]}
    v.add("tamaños de etapas", cfg["ETAPAS"], {e: len(s) for e, s in conjuntos.items()},
          all(len(conjuntos[e]) == n for e, n in cfg["ETAPAS"].items()))
    v.add("depuracion ⊂ prototipo ⊂ final", "sí", "sí",
          conjuntos["depuracion"] < conjuntos["prototipo"] < conjuntos["final"])
    v.add("toi_real solo con clases limpias", cfg["CLASES_TOI_REAL"], sorted(reales.clasificaciones.unique()),
          reales.clasificaciones.isin(cfg["CLASES_TOI_REAL"]).all())
    for nombre, grupo in (("sin_toi", resto), ("toi_real", reales)):
        c = grupo.estrato_tmag.value_counts().to_dict()
        v.add(f"estratos Tmag no vacíos ({nombre})", len(cfg["BORDES_TMAG"]) - 1, c,
              len(c) == len(cfg["BORDES_TMAG"]) - 1)
        v.add(f"reparto igualado entre estratos ({nombre})", "máx - mín <= 1", max(c.values()) - min(c.values()),
              max(c.values()) - min(c.values()) <= 1)
    dist = m.groupby(["sector_elegido", "grupo"]).size().unstack(fill_value=0)
    v.add("todos los sectores representados", len(cfg["SECTORES"]), len(dist), len(dist) == len(cfg["SECTORES"]))
    print(dist.to_string())
    print(m.groupby(["estrato_tmag", "grupo"]).size().unstack(fill_value=0).to_string())
    v.log.info("por sector:\n%s", dist.to_string())
    util.guardar_csv(est, stars.ESTRELLAS)
    v.cerrar()
    return est
