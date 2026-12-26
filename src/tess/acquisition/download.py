"""Paso 7: descarga validada y reanudable de curvas de luz."""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import pandas as pd
from astropy.io import fits

from . import config, inventory, sample, stars, util

DESCARGAS = config.MANIFESTS / "descargas.csv"
MEDICION = config.MANIFESTS / "medicion_descarga.json"
COLUMNAS = ["tic", "sector", "archivo", "estado", "bytes", "fecha_descarga", "mensaje_error"]
PARALELO = 4
PAUSA = 0.2
_local = threading.local()


def validar_fits(ruta: Path, tic: int, sector: int) -> None:
    """Lanza ValueError si el archivo no es la curva de 2 min esperada."""
    if not ruta.exists() or ruta.stat().st_size == 0:
        raise ValueError("archivo vacío o inexistente")
    with fits.open(ruta, memmap=False) as h:
        if int(h[0].header["SECTOR"]) != sector:
            raise ValueError(f"SECTOR {h[0].header['SECTOR']} != {sector}")
        if int(h[0].header["TICID"]) != tic:
            raise ValueError(f"TICID {h[0].header['TICID']} != {tic}")
        seg = float(h[1].header["TIMEDEL"]) * 86400
        if abs(seg - 120) > 1:
            raise ValueError(f"TIMEDEL {seg:.1f} s != 120 s")
        faltan = {"TIME", "PDCSAP_FLUX", "QUALITY"} - set(h[1].columns.names)
        if faltan:
            raise ValueError(f"faltan columnas {sorted(faltan)}")
        # leer los datos detecta archivos truncados
        if len(h[1].data["PDCSAP_FLUX"]) != h[1].header["NAXIS2"] or len(h[1].data["QUALITY"]) == 0:
            raise ValueError("tabla incompleta")


def descargar_uno(tic: int, sector: int, archivo: str, log) -> dict:
    """Descarga a .part, valida y renombra. Devuelve la fila del manifest."""
    destino = config.CURVAS / archivo
    parte = destino.with_name(archivo + ".part")
    fila = {"tic": tic, "sector": sector, "archivo": archivo, "fecha_descarga": "", "mensaje_error": ""}
    if not hasattr(_local, "sesion"):
        _local.sesion = util.SesionConTimeout()

    def bajar():
        try:
            with _local.sesion.get(inventory.URL_ARCHIVO.format(archivo=archivo), stream=True,
                                   allow_redirects=True) as r:
                r.raise_for_status()
                util.exigir_https(r)
                with parte.open("wb") as f:
                    for bloque in r.iter_content(1 << 16):
                        f.write(bloque)
            validar_fits(parte, tic, sector)
            parte.replace(destino)
        finally:
            parte.unlink(missing_ok=True)

    try:
        util.con_reintentos(bajar, log, archivo)
        fila.update(estado="ok", bytes=destino.stat().st_size,
                    fecha_descarga=datetime.now().isoformat(timespec="seconds"))
    except Exception as e:
        fila.update(estado="error", bytes=0, mensaje_error=f"{type(e).__name__}: {e}"[:300])
        log.error("%s: %s", archivo, fila["mensaje_error"])
    time.sleep(PAUSA)
    return fila


def plan_descargas() -> pd.DataFrame:
    """Una curva (la del sector_elegido) por estrella de la muestra, en orden."""
    cfg = config.leer_config()
    m = sample.en_etapa(util.leer_csv(stars.ESTRELLAS), cfg, "final")
    inv = util.leer_csv(inventory.INVENTARIO)
    plan = m[["tic", "sector_elegido"]].rename(columns={"sector_elegido": "sector"}).merge(
        inv, on=["tic", "sector"], how="left", validate="1:1")
    if len(plan) != len(m) or plan.archivo.isna().any():
        raise util.VerificacionFallida("hay estrellas de la muestra sin curva en el inventario")
    return plan


def cargar_manifest(plan: pd.DataFrame) -> pd.DataFrame:
    previo = util.leer_csv(DESCARGAS) if DESCARGAS.exists() else pd.DataFrame(columns=COLUMNAS)
    previo = {r["archivo"]: r for r in previo.fillna("").to_dict("records")}
    filas = []
    for r in plan.itertuples():
        base = {"tic": r.tic, "sector": r.sector, "archivo": r.archivo, "estado": "pendiente",
                "bytes": 0, "fecha_descarga": "", "mensaje_error": ""}
        filas.append(previo.get(r.archivo, base))
    ajenos = set(previo) - set(plan.archivo)
    if ajenos:
        raise util.VerificacionFallida(f"descargas.csv tiene {len(ajenos)} archivos fuera de la muestra")
    return pd.DataFrame(filas, columns=COLUMNAS).set_index("archivo", drop=False)


def descargar(n: int) -> dict:
    """Deja válidas las primeras `n` curvas del plan. Devuelve la medición."""
    log = util.obtener_log("paso7")
    man = cargar_manifest(plan_descargas())
    pendientes = []
    for r in man.iloc[:n].itertuples(index=False):
        ruta = config.CURVAS / r.archivo
        if ruta.exists():
            try:
                validar_fits(ruta, r.tic, r.sector)
                man.loc[r.archivo, ["estado", "bytes", "mensaje_error"]] = ["ok", ruta.stat().st_size, ""]
                continue
            except Exception as e:
                log.warning("%s no válido, se vuelve a bajar: %s", r.archivo, e)
                ruta.unlink()
        pendientes.append((r.tic, r.sector, r.archivo))
    guardar = lambda: util.guardar_csv(man[COLUMNAS], DESCARGAS)
    guardar()
    t0, nuevos, total_bytes = time.time(), 0, 0
    with ThreadPoolExecutor(PARALELO) as pool:
        futuros = [pool.submit(descargar_uno, *p, log) for p in pendientes]
        for i, f in enumerate(as_completed(futuros), 1):
            fila = f.result()
            man.loc[fila["archivo"], COLUMNAS] = [fila[c] for c in COLUMNAS]
            if fila["estado"] == "ok":
                nuevos += 1
                total_bytes += fila["bytes"]
            if i % 25 == 0:
                guardar()
                print(f"{i}/{len(pendientes)} en {time.time() - t0:.0f} s", flush=True)
    guardar()
    return {"nuevos_ok": nuevos, "errores": len(pendientes) - nuevos,
            "segundos": round(time.time() - t0, 1), "bytes": total_bytes}


def prueba_20() -> dict:
    """Regla 11: baja 20 archivos, mide y extrapola a N_FINAL."""
    n_final = config.leer_config()["N_FINAL"]
    if not MEDICION.exists():
        med = descargar(20)
        if med["nuevos_ok"] == 0:
            raise util.VerificacionFallida(f"la prueba no descargó archivos nuevos: {med}")
        med["mb_medio"] = med["bytes"] / med["nuevos_ok"] / 1e6
        med["s_por_archivo"] = med["segundos"] / med["nuevos_ok"]
        med["extrapolacion_min"] = med["s_por_archivo"] * n_final / 60
        med["extrapolacion_gb"] = med["mb_medio"] * n_final / 1e3
        MEDICION.write_text(json.dumps(med, indent=2))
    med = json.loads(MEDICION.read_text())
    v = util.Verificaciones("paso7_prueba")
    v.add("20 archivos descargados y validados", 20, f"{med['nuevos_ok']} ok, {med['errores']} errores",
          med["nuevos_ok"] == 20 and med["errores"] == 0)
    v.add("tamaño medio (MB)", "≈2,04 (±15 %)", round(med["mb_medio"], 3), abs(med["mb_medio"] / 2.04 - 1) <= 0.15)
    v.add("extrapolación a 5.000", "informativo",
          f"{med['extrapolacion_min']:.0f} min, {med['extrapolacion_gb']:.1f} GB "
          f"({med['s_por_archivo']:.2f} s/archivo, {PARALELO} en paralelo)", True)
    v.cerrar()
    return med


def descargar_etapa(etapa: str) -> None:
    """Descarga una etapa (acumulativa) y verifica disco contra manifest."""
    n = config.leer_config()["ETAPAS"][etapa]
    med = descargar(n)
    v = util.Verificaciones(f"paso7_{etapa}")
    man = util.leer_csv(DESCARGAS)
    ok = set(man.archivo[man.estado == "ok"])
    disco = {p.name for p in config.CURVAS.glob("*.fits")}
    errores = man[man.estado == "error"]
    v.add("filas ok de la etapa", n, len(ok), len(ok) >= n)
    v.add("archivos en disco == filas ok", len(ok), len(disco), len(disco) == len(ok))
    v.add("sin huérfanos", 0, len(disco - ok), not disco - ok)
    partes = list(config.CURVAS.glob("*.part"))
    v.add("sin .part", 0, len(partes), not partes)
    mb = man.bytes[man.estado == "ok"].mean() / 1e6
    v.add("tamaño medio (MB)", "≈2,04 (±15 %)", round(mb, 3), abs(mb / 2.04 - 1) <= 0.15)
    v.add("errores de descarga", 0, errores.archivo.tolist()[:10] if len(errores) else 0, errores.empty)
    v.log.info("medición: %s", med)
    v.cerrar()


def paso7() -> None:
    prueba_20()
    for etapa in ("depuracion", "prototipo", "final"):
        descargar_etapa(etapa)
