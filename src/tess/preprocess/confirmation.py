"""Confirmación independiente de la fase B con estrellas fuera de las 5.000. No ajusta nada."""

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np
import pandas as pd

from tess.acquisition import config, download, inventory, sample, util

from . import classic, clean, run

N = 300
CURVAS = config.DATA / "raw" / "lightcurves_confirmacion"
SALIDA = config.INTERIM / "confirmacion_independiente"
MUESTRA = config.MANIFESTS / "confirmacion_independiente.csv"


def elegir() -> pd.DataFrame:
    """Candidatas sin TOI, Tmag <= corte, fuera de las 5.000; se fija una sola vez."""
    if MUESTRA.exists():
        return pd.read_csv(MUESTRA)
    cfg = config.leer_config()
    est = pd.read_csv(config.MANIFESTS / "estrellas.csv")
    libres = est[est.grupo.isna() & (est.n_toi == 0) & (est.Tmag <= cfg["CORTE_TMAG"]) & est.estrato_tmag.notna()]
    rng = np.random.default_rng([clean.SEMILLA, 2])
    m = sample.muestrear_estratificado(libres, ["estrato_tmag"], N, rng)[["tic", "sector_elegido"]]
    inv = pd.read_csv(inventory.INVENTARIO)
    m = m.rename(columns={"sector_elegido": "sector"}).merge(inv, on=["tic", "sector"], how="left", validate="1:1")
    util.guardar_csv(m.sort_values("tic"), MUESTRA)
    return pd.read_csv(MUESTRA)


def descargar(m: pd.DataFrame) -> None:
    """Descarga y valida con las funciones de la fase A, en una carpeta aparte."""
    CURVAS.mkdir(parents=True, exist_ok=True)
    pendientes = [r for r in m.itertuples() if not (CURVAS / r.archivo).exists()]
    log = util.obtener_log("confirmacion_independiente")
    original, config.CURVAS = config.CURVAS, CURVAS
    try:
        with ThreadPoolExecutor(download.PARALELO) as pool:
            filas = list(pool.map(lambda r: download.descargar_uno(r.tic, r.sector, r.archivo, log), pendientes))
    finally:
        config.CURVAS = original
    errores = [f for f in filas if f["estado"] != "ok"]
    if errores:
        raise util.VerificacionFallida(f"{len(errores)} descargas con error")
    for r in m.itertuples():
        download.validar_fits(CURVAS / r.archivo, r.tic, r.sector)


def integridad(tarea: tuple) -> dict:
    """Procesa dos veces una curva y compara; escribe fuera de data/interim/limpias."""
    tic, archivo = tarea
    crudo = run.leer(archivo)
    hashes = []
    for _ in range(2):
        df = clean.limpiar(crudo)
        planos = {f"w{w:g}": classic.aplanar(df, w) for w in classic.VENTANAS_DIAS}
        arrays = {c: df[c].to_numpy() for c in ["time", "flux_ppm", "segmento", *run.BANDERAS]}
        hashes.append(clean.guardar_npz(SALIDA / f"{tic}.npz", {**arrays, **planos}, {"hash": clean.hash_config()}))
    bueno = clean.valido(df.drop(columns="f_fulguracion"))
    return {"tic": tic, **clean.embudo(df), "perdidas": len(crudo) - len(df), "iguales": hashes[0] == hashes[1],
            "max_mediana_ppm": float(df.flux_ppm[bueno].groupby(df.segmento[bueno]).median().abs().max()),
            "amplitud": clean.amplitud(df)}


def main() -> None:
    m = elegir()
    assert len(m) == N and not set(m.tic) & set(run.muestra("final").tic)
    descargar(m)
    # ruta absoluta: run.leer la respeta
    m = m.assign(archivo=[str(CURVAS / a) for a in m.archivo], conjunto="confirmacion")
    with ProcessPoolExecutor() as pool:
        r = pd.DataFrame(list(pool.map(integridad, zip(m.tic, m.archivo))))
    util.guardar_csv(r, config.MANIFESTS / "confirmacion_independiente_curvas.csv")
    detalle, g = run.medir_fulguraciones(m, [("ambos", 5, 20)])
    iny = run.validar(m, "inyecciones_independiente")

    lejos = iny[iny.estrato == "lejos"]
    cerca = iny[iny.estrato == "cerca"]
    ret = lejos.groupby("duracion_h")[["ret_2", "ret_3"]].median()
    f = g.iloc[0]
    frac = r.quita_fulguracion / r.total
    tronco = 100 * lejos.marcados.sum() / lejos.en_transito.sum()
    corto = ret[ret.index <= 4]
    checks = [
        ("filas perdidas", int(r.perdidas.sum()), r.perdidas.sum() == 0),
        ("hash distinto entre corridas", int((~r.iguales).sum()), r.iguales.all()),
        ("max |mediana| ppm", r.max_mediana_ppm.max(), r.max_mediana_ppm.max() < 1),
        ("tránsito marcado % (lejos)", round(tronco, 3), tronco < 1),
        ("retención <= 4 h (mín; máx)", f"{corto.min().min():.3f}; {corto.max().max():.3f}", corto.min().min() >= 0.95),
        ("fulguraciones recuperadas", round(f.recuperacion, 4), f.recuperacion >= 0.9),
        ("fulguraciones cubiertas", round(f.cobertura, 4), f.cobertura >= 0.85),
        ("max filas por estrella %", round(100 * frac.max(), 2), frac.max() < 0.01),
    ]
    for nombre, valor, pasa in checks:
        print(f"{nombre} | {valor} | {'PASA' if pasa else 'FALLA'}")
    print("estrellas >= 1 %:", r.tic[frac >= 0.01].tolist(), "| omitidas por amplitud:",
          r.tic[r.amplitud > clean.PARAMS["FULG_AMPLITUD_MAX"]].tolist())
    print("cerca de huecos %:", round(100 * cerca.marcados.sum() / cerca.en_transito.sum(), 2))
    print(ret.round(3).to_string())


if __name__ == "__main__":
    main()
