"""Paso 2: tabla TOI del NASA Exoplanet Archive."""

import pandas as pd
import pyvo

from . import config, inventory, util

TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP"
COLUMNAS = ["tid", "toi", "tfopwg_disp", "st_tmag", "pl_tranmid", "pl_orbper",
            "pl_trandurh", "pl_trandep", "st_rad"]
CRUDO = config.MANIFESTS / "toi_crudo.csv"
POR_ESTRELLA = config.MANIFESTS / "toi_por_estrella.csv"
REF_FILAS, REF_ESTRELLAS = 8173, 7833
REF_NULOS = {"pl_orbper": 109, "pl_trandurh": 4, "st_rad": 631}
CLASES = {"PC", "FP", "CP", "KP", "APC", "FA"}


def consultar_toi(log) -> pd.DataFrame:
    """Consulta TAP de los TOI con clasificación."""
    consulta = f"select {', '.join(COLUMNAS)} from toi where tfopwg_disp is not null"

    def pedir():
        servicio = pyvo.dal.TAPService(TAP, session=util.SesionConTimeout())
        return servicio.search(consulta).to_table().to_pandas()

    return util.con_reintentos(pedir, log, "TAP toi")


def agrupar_por_estrella(crudo: pd.DataFrame) -> pd.DataFrame:
    """Una fila por estrella: n_toi, clasificaciones únicas y st_tmag."""
    g = crudo.groupby("tid", sort=True)
    res = pd.DataFrame({
        "n_toi": g.size(),
        "clasificaciones": g.tfopwg_disp.agg(lambda s: ",".join(sorted(set(s)))),
        "st_tmag": g.st_tmag.median(),
    })
    return res.rename_axis("tic").reset_index().astype({"tic": "int64"})


def paso2() -> pd.DataFrame:
    """Descarga (una vez) la tabla TOI, la agrupa y verifica."""
    v = util.Verificaciones("paso2")
    if CRUDO.exists():
        crudo = pd.read_csv(CRUDO)
        v.log.info("se reutiliza %s", CRUDO.name)
    else:
        crudo = consultar_toi(v.log)
        crudo = crudo[COLUMNAS].sort_values(["tid", "toi"], ignore_index=True)
        util.guardar_csv(crudo, CRUDO)
        crudo = pd.read_csv(CRUDO)

    v.add("tid sin nulos", 0, int(crudo.tid.isna().sum()), crudo.tid.notna().all())
    crudo = crudo.astype({"tid": "int64"})
    v.cerca("filas (TOI clasificados)", REF_FILAS, len(crudo))
    v.cerca("estrellas distintas", REF_ESTRELLAS, int(crudo.tid.nunique()))
    for col, ref in REF_NULOS.items():
        nulos = int(crudo[col].isna().sum())
        v.add(f"nulos {col}", ref, nulos, nulos == ref)
    otras = sorted(set(crudo.tfopwg_disp) - CLASES)
    v.add("clasificaciones conocidas", "PC,FP,CP,KP,APC,FA", otras or "solo esas", not otras)

    est = agrupar_por_estrella(crudo)
    v.add("len(toi_por_estrella) == tid únicos", crudo.tid.nunique(), len(est), len(est) == crudo.tid.nunique())
    util.guardar_csv(est, POR_ESTRELLA)
    mixtas = est[est.clasificaciones.str.contains(",")]
    util.guardar_csv(mixtas, config.MANIFESTS / "toi_mixtas.csv")
    v.add("clasificaciones mixtas contadas y listadas", "informativo",
          f"{len(mixtas)}: {mixtas.clasificaciones.value_counts().to_dict()}", True)
    inv = util.leer_csv(inventory.INVENTARIO)
    con = inv[inv.tic.isin(est.tic)]
    v.cerca("estrellas con TOI en el inventario", 3485, int(con.tic.nunique()))
    v.cerca("curvas de estrellas con TOI", 6185, len(con))
    v.cerrar()
    return est
