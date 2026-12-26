"""Paso 4: catálogo TIC (MAST) por lotes ordenados y reanudables."""

import time

import numpy as np
import pandas as pd
from astroquery.mast.collections import CatalogsClass

from . import candidates, config, util

COLUMNAS = ["ID", "Tmag", "rad", "mass", "Teff", "logg"]
TAM_LOTE = 1000


def partir_lotes(ids, tam: int = TAM_LOTE) -> list:
    """IDs únicos y ordenados, partidos en lotes de como máximo `tam`."""
    ids = np.unique(np.asarray(ids, dtype="int64"))
    return np.array_split(ids, int(np.ceil(len(ids) / tam)))


def cliente_mast() -> CatalogsClass:
    """Cliente TIC con timeout: astroquery.mast no pone uno en sus peticiones."""
    cliente = CatalogsClass()
    original = cliente._session.request

    def request(method, url, *args, **kw):
        if kw.get("timeout") is None:
            kw["timeout"] = util.TIMEOUT
        return original(method, url, *args, **kw)

    cliente._session.request = request
    return cliente


def validar_lote(df: pd.DataFrame, ids, nombre: str) -> None:
    """Un lote debe tener las columnas esperadas y solo IDs que se le pidieron."""
    if list(df.columns) != COLUMNAS:
        raise util.VerificacionFallida(f"{nombre}: columnas {list(df.columns)}")
    ajenos = set(df.ID) - set(int(i) for i in ids)
    if ajenos or df.ID.duplicated().any():
        raise util.VerificacionFallida(f"{nombre}: {len(ajenos)} IDs ajenos o repetidos (lote obsoleto)")


def descargar_lotes(lotes, log) -> list:
    cliente = None
    rutas = []
    for i, ids in enumerate(lotes):
        ruta = config.LOTES_TIC / f"tic_lote_{i:03d}.csv"
        rutas.append(ruta)
        if ruta.exists():
            validar_lote(pd.read_csv(ruta), ids, ruta.name)
            continue
        cliente = cliente or cliente_mast()

        def pedir():
            t = cliente.query_criteria(catalog="Tic", ID=[int(x) for x in ids])
            return t[COLUMNAS].to_pandas()

        t0 = time.time()
        df = util.con_reintentos(pedir, log, ruta.name)
        df["ID"] = df["ID"].astype("int64")
        df = df.sort_values("ID", ignore_index=True)
        validar_lote(df, ids, ruta.name)
        util.guardar_csv(df, ruta)
        log.info("%s: %d/%d IDs en %.0f s", ruta.name, len(df), len(ids), time.time() - t0)
        print(f"{ruta.name} ({i + 1}/{len(lotes)}): {len(df)}/{len(ids)} en {time.time() - t0:.0f} s", flush=True)
        time.sleep(1)
    return rutas


def leer_tic(rutas) -> pd.DataFrame:
    return pd.concat([pd.read_csv(r) for r in rutas], ignore_index=True)


def paso4() -> pd.DataFrame:
    v = util.Verificaciones("paso4")
    cand = util.leer_csv(candidates.CANDIDATOS)
    lotes = partir_lotes(cand.tic)
    todo = leer_tic(descargar_lotes(lotes, v.log))

    v.add("lotes de <= 1000", "<= 1000", max(len(x) for x in lotes), max(len(x) for x in lotes) <= TAM_LOTE)
    faltan = sorted(set(cand.tic) - set(todo.ID))
    util.guardar_csv(pd.DataFrame({"tic": faltan}, dtype="int64"), config.MANIFESTS / "tic_faltantes.csv")
    v.add("IDs pedidos vs recibidos", len(cand), f"{len(todo)} (faltan {len(faltan)})",
          len(faltan) <= 0.01 * len(cand))
    rep = int(todo.ID.duplicated().sum())
    v.add("sin IDs repetidos entre lotes", 0, rep, rep == 0)
    quita = len(todo) - len(todo.drop_duplicates("ID"))
    v.add("drop_duplicates('ID') no elimina nada", 0, quita, quita == 0)
    v.add("columnas exactas", COLUMNAS, list(todo.columns), list(todo.columns) == COLUMNAS)
    extra = len(list(config.LOTES_TIC.glob("tic_lote_*.csv"))) - len(lotes)
    v.add("sin lotes sobrantes en la carpeta", 0, extra, extra == 0)
    v.cerrar()
    return todo
