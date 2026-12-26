"""Pasos 0 y 1: configuración e inventario de curvas por sector."""

import re
import time

import pandas as pd

from . import config, util

REGEX = re.compile(r"-o (tess\d+-s(\d{4})-(\d{16})-\d{4}-s_lc\.fits) https")
URL_SCRIPT = "https://archive.stsci.edu/missions/tess/download_scripts/sector/tesscurl_sector_{s}_lc.sh"
URL_ARCHIVO = "https://mast.stsci.edu/api/v0.1/Download/file/?uri=mast:TESS/product/{archivo}"
INVENTARIO = config.MANIFESTS / "curvas_inventario.csv"

REFERENCIA_SECTOR = {
    2: 15994, 11: 19990, 20: 19967, 27: 19997, 29: 19995, 37: 19991, 43: 19995, 48: 19996,
    63: 11053, 64: 12101, 75: 11845, 78: 9923, 87: 12994, 92: 12999, 97: 13000, 100: 12988,
}
REF_TOTAL, REF_ESTRELLAS = 252828, 183417
REF_APARICIONES = {"1": 147549, "2": 21223, "3": 6860, "4": 3275, "5-9": 4510}


def paso0() -> dict:
    """Escribe y valida config.json."""
    cfg = config.inicializar_config()
    v = util.Verificaciones("paso0")
    s = cfg["SECTORES"]
    v.add("16 sectores enteros únicos en [1,109]", "16",
          len(set(s)), len(s) == len(set(s)) == 16 and all(type(x) is int and 1 <= x <= 109 for x in s))
    suma = sum(cfg["PARTICION"].values())
    v.add("PARTICION suma 1", 1.0, round(suma, 10), abs(suma - 1) < 1e-9)
    v.cerrar()
    return cfg


def parsear_script(texto: str):
    """Devuelve (filas [(tic, sector, archivo)], líneas `curl` sin parsear)."""
    filas, sin_parsear = [], []
    for linea in texto.splitlines():
        if not linea.startswith("curl"):
            continue
        m = REGEX.search(linea)
        if m and linea.split()[-1] == URL_ARCHIVO.format(archivo=m.group(1)):
            filas.append((int(m.group(3)), int(m.group(2)), m.group(1)))
        else:
            sin_parsear.append(linea)
    return filas, sin_parsear


def descargar_script(sector: int, sesion, log):
    """Descarga (una sola vez) el script oficial del sector."""
    ruta = config.SCRIPTS / f"tesscurl_sector_{sector}_lc.sh"
    if ruta.exists():
        return ruta

    def bajar():
        r = sesion.get(URL_SCRIPT.format(s=sector))
        r.raise_for_status()
        util.exigir_https(r)
        tmp = ruta.with_name(ruta.name + ".part")
        tmp.write_bytes(r.content)
        tmp.replace(ruta)

    util.con_reintentos(bajar, log, f"script sector {sector}")
    time.sleep(0.5)
    return ruta


def paso1() -> pd.DataFrame:
    """Construye curvas_inventario.csv y lo verifica."""
    cfg = config.leer_config()
    v = util.Verificaciones("paso1")
    sesion = util.SesionConTimeout()
    filas, n_curl, n_malas, sector_mal, prohibidos = [], 0, 0, 0, 0
    for s in sorted(cfg["SECTORES"]):
        texto = descargar_script(s, sesion, v.log).read_text()
        f, malas = parsear_script(texto)
        n_curl += sum(l.startswith("curl") for l in texto.splitlines())
        n_malas += len(malas)
        prohibidos += sum(("_tp.fits" in l) or ("fast-lc" in l) for l in texto.splitlines())
        sector_mal += sum(sec != s for _, sec, _ in f)
        filas += f
        v.log.info("sector %d: %d curvas", s, len(f))
    inv = pd.DataFrame(filas, columns=["tic", "sector", "archivo"]).astype({"tic": "int64"})
    inv = inv.sort_values(["sector", "tic"], ignore_index=True)

    v.add("a. sector del nombre == sector pedido", 0, sector_mal, sector_mal == 0)
    dup = int(inv.duplicated(["tic", "sector"]).sum())
    v.add("b. (tic, sector) sin duplicados", 0, dup, dup == 0)
    v.add("b. archivo único", 0, int(inv.archivo.duplicated().sum()), inv.archivo.is_unique)
    v.cerca("c. total de curvas", REF_TOTAL, len(inv))
    por_sector = inv.sector.value_counts()
    for s, ref in REFERENCIA_SECTOR.items():
        v.cerca(f"c. curvas sector {s}", ref, int(por_sector.get(s, 0)))
    v.cerca("c. estrellas distintas", REF_ESTRELLAS, int(inv.tic.nunique()))
    n = inv.groupby("tic").size()
    apar = {"1": (n == 1).sum(), "2": (n == 2).sum(), "3": (n == 3).sum(), "4": (n == 4).sum(),
            "5-9": n.between(5, 9).sum()}
    for k, ref in REF_APARICIONES.items():
        v.cerca(f"c. estrellas en {k} sectores", ref, int(apar[k]))
    v.add("d. líneas curl == filas", n_curl, len(inv), n_curl == len(inv) and n_malas == 0)
    v.add("e. sin _tp.fits ni fast-lc", 0, prohibidos, prohibidos == 0)
    util.guardar_csv(inv, INVENTARIO)
    v.cerrar()
    return inv
