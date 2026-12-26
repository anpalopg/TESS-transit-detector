"""Paso 3: grupo de candidatos."""

import numpy as np
import pandas as pd

from . import config, inventory, toi, util

CANDIDATOS = config.MANIFESTS / "candidatos.csv"


def asignar_sector(inv: pd.DataFrame, semilla: int) -> pd.DataFrame:
    """Un sector al azar por estrella (estrellas y sectores ordenados)."""
    inv = inv.sort_values(["tic", "sector"], ignore_index=True)
    tics, inicio, n = np.unique(inv.tic.to_numpy(), return_index=True, return_counts=True)
    rng = np.random.default_rng(semilla)
    elegido = inv.sector.to_numpy()[inicio + rng.integers(0, n)]
    return pd.DataFrame({"tic": tics, "sector_elegido": elegido, "n_sectores": n})


def elegir_candidatos(estrellas: pd.DataFrame, tics_toi, n_por_sector: int, semilla: int) -> pd.DataFrame:
    """Todas las estrellas con TOI + hasta `n_por_sector` sin TOI por sector."""
    estrellas = estrellas.sort_values("tic", ignore_index=True)
    tiene = estrellas.tic.isin(tics_toi)
    partes = [estrellas[tiene]]
    rng = np.random.default_rng(semilla)
    for _, grupo in estrellas[~tiene].groupby("sector_elegido", sort=True):
        idx = rng.choice(len(grupo), size=min(n_por_sector, len(grupo)), replace=False)
        partes.append(grupo.iloc[np.sort(idx)])
    cand = pd.concat(partes).sort_values("tic", ignore_index=True)
    cand["tiene_toi"] = cand.tic.isin(tics_toi)
    return cand


def paso3() -> pd.DataFrame:
    cfg = config.leer_config()
    v = util.Verificaciones("paso3")
    inv = util.leer_csv(inventory.INVENTARIO)
    tics_toi = util.leer_csv(toi.POR_ESTRELLA).tic
    estrellas = asignar_sector(inv, cfg["SEMILLA"])
    cand = elegir_candidatos(estrellas, tics_toi, cfg["N_SIN_TOI_POR_SECTOR"], cfg["SEMILLA"])

    v.add("tic único", len(cand), cand.tic.nunique(), cand.tic.is_unique)
    con_inv = set(inv.tic) & set(tics_toi)
    faltan = len(con_inv - set(cand.tic))
    v.add("todo tic con TOI del inventario presente", f"{len(con_inv)} presentes", f"faltan {faltan}", faltan == 0)
    pares = set(zip(inv.tic, inv.sector))
    malos = sum(p not in pares for p in zip(cand.tic, cand.sector_elegido))
    v.add("sector_elegido es real para la estrella", 0, malos, malos == 0)
    conteo = cand.groupby(["sector_elegido", "tiene_toi"]).size().unstack(fill_value=0)
    v.add("sin TOI por sector <= N_SIN_TOI_POR_SECTOR", cfg["N_SIN_TOI_POR_SECTOR"],
          int(conteo[False].max()), conteo[False].max() <= cfg["N_SIN_TOI_POR_SECTOR"])
    print(conteo.rename(columns={False: "sin_toi", True: "con_toi"}).to_string())
    v.log.info("conteo por sector:\n%s", conteo.to_string())
    util.guardar_csv(cand, CANDIDATOS)
    v.cerrar()
    return cand
