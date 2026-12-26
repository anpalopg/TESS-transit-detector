"""Paso 5: tabla de estrellas (candidatos + TIC + TOI)."""

import pandas as pd

from . import candidates, config, tic, toi, util

ESTRELLAS = config.MANIFESTS / "estrellas.csv"


def unir(cand: pd.DataFrame, cat: pd.DataFrame, por_estrella: pd.DataFrame) -> pd.DataFrame:
    """candidatos ⟕ TIC ⟕ toi_por_estrella, verificando cada merge."""
    cat = cat.rename(columns={"ID": "tic"}).astype({"tic": "int64"})
    res = util.merge_izquierdo(util.merge_izquierdo(cand, cat), por_estrella)
    res["n_toi"] = res.n_toi.fillna(0).astype("int64")
    return res


def paso5() -> pd.DataFrame:
    v = util.Verificaciones("paso5")
    cand = util.leer_csv(candidates.CANDIDATOS)
    rutas = [config.LOTES_TIC / f"tic_lote_{i:03d}.csv" for i in range(len(tic.partir_lotes(cand.tic)))]
    est = unir(cand, tic.leer_tic(rutas), util.leer_csv(toi.POR_ESTRELLA))

    v.add("len() sin cambios tras los merges", len(cand), len(est), len(est) == len(cand))
    v.add("tic único y sin columnas _x/_y", "sí", "sí",
          est.tic.is_unique and not any(c.endswith(("_x", "_y")) for c in est.columns))
    v.add("n_toi > 0 == tiene_toi", 0, int(((est.n_toi > 0) != est.tiene_toi).sum()),
          ((est.n_toi > 0) == est.tiene_toi).all())
    for col, ref in [("Tmag", 0.0), ("rad", 6.3), ("Teff", 4.5), ("mass", 24.7), ("logg", 24.7)]:
        pct = 100 * est[col].isna().mean()
        obtenido = f"{int(est[col].isna().sum())} ({pct:.2f} %)"
        if col == "Tmag":
            v.add("nulos Tmag", "~0 %", obtenido, pct < 0.5)
        else:  # la referencia es solo del sector 1: se avisa, no se detiene
            v.add(f"nulos {col}", f"S1: {ref} %", obtenido, abs(pct - ref) <= 1, bloqueante=False)
    distintas = int((est.mass.isna() != est.logg.isna()).sum())
    v.add("mass y logg faltan juntas", 0, distintas, distintas == 0)
    d = (est.Tmag - est.st_tmag)[est.n_toi > 0].abs().dropna()
    v.add("|Tmag TIC - st_tmag TOI| (mediana; máx)", "mediana < 0,05",
          f"{d.median():.4f}; {d.max():.3f}", d.median() < 0.05)
    lejos = est.tic[(est.Tmag - est.st_tmag).abs() > 0.5].tolist()
    v.add("estrellas con |Tmag TIC - st_tmag| > 0,5", "informativo", f"{len(lejos)}: {lejos}", True)
    util.guardar_csv(est, ESTRELLAS)
    v.cerrar()
    return est
