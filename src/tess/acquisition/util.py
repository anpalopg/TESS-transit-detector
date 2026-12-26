"""Utilidades comunes: verificaciones, CSV, logging y red."""

import logging
import os
import time
from pathlib import Path

import pandas as pd
import requests

from . import config

TIMEOUT = (15, 120)
MAX_REINTENTOS = 3


class VerificacionFallida(Exception):
    """Una verificación bloqueante no pasó: hay que detenerse."""


class Verificaciones:
    """Acumula las comprobaciones de un paso, las imprime y detiene si alguna FALLA."""

    def __init__(self, paso: str):
        self.paso = paso
        self.filas = []
        self.log = obtener_log(paso)

    def add(self, nombre, esperado, obtenido, pasa, bloqueante=True):
        estado = "PASA" if pasa else ("FALLA" if bloqueante else "AVISO")
        self.filas.append(
            {"paso": self.paso, "comprobacion": nombre, "esperado": str(esperado),
             "obtenido": str(obtenido), "estado": estado}
        )
        nivel = {"PASA": logging.INFO, "AVISO": logging.WARNING, "FALLA": logging.ERROR}[estado]
        self.log.log(nivel, "%s | esperado=%s | obtenido=%s | %s", nombre, esperado, obtenido, estado)

    def cerca(self, nombre, esperado, obtenido, tol=0.01):
        """Pasa si la diferencia relativa no supera `tol`."""
        self.add(nombre, f"{esperado} (±{tol:.0%})", obtenido, abs(obtenido - esperado) <= tol * esperado)

    def cerrar(self) -> pd.DataFrame:
        tabla = pd.DataFrame(self.filas)
        guardar_csv(tabla, config.CHECKS / f"{self.paso}.csv")
        print(f"\n=== {self.paso} ===")
        print(tabla.drop(columns="paso").to_string(index=False, max_colwidth=90))
        fallas = tabla[tabla.estado == "FALLA"]
        if len(fallas):
            raise VerificacionFallida(f"{self.paso}: {', '.join(fallas.comprobacion)}")
        return tabla


def obtener_log(paso: str) -> logging.Logger:
    """Logger con un archivo por paso en data/manifests/logs/."""
    config.LOGS.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger(f"tess.acquisition.{paso}")
    ruta = str(config.LOGS / f"{paso}.log")
    if not any(getattr(h, "baseFilename", None) == ruta for h in log.handlers):
        log.handlers.clear()
        h = logging.FileHandler(ruta)
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(h)
        log.setLevel(logging.INFO)
    return log


def guardar_csv(df: pd.DataFrame, ruta: Path) -> None:
    """Escribe un CSV de forma atómica (temporal + renombrado)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(ruta.name + ".tmp")
    df.to_csv(tmp, index=False)
    os.replace(tmp, ruta)


def leer_csv(ruta: Path, **kw) -> pd.DataFrame:
    """Lee un CSV y exige que `tic` sea int64."""
    df = pd.read_csv(ruta, **kw)
    if "tic" in df.columns and df["tic"].dtype != "int64":
        raise VerificacionFallida(f"{ruta.name}: tic es {df['tic'].dtype}, no int64")
    return df


def merge_izquierdo(izq: pd.DataFrame, der: pd.DataFrame, llave: str = "tic") -> pd.DataFrame:
    """Merge `left` 1:1 con comprobaciones de dtype, unicidad, longitud y columnas."""
    for nombre, df in (("izquierda", izq), ("derecha", der)):
        if df[llave].dtype != "int64":
            raise VerificacionFallida(f"merge: {llave} de la {nombre} no es int64")
        if df[llave].duplicated().any():
            raise VerificacionFallida(f"merge: {llave} repetido en la {nombre}")
    repetidas = (set(izq.columns) & set(der.columns)) - {llave}
    if repetidas:
        raise VerificacionFallida(f"merge: columnas repetidas {sorted(repetidas)}")
    res = izq.merge(der, on=llave, how="left")
    if len(res) != len(izq):
        raise VerificacionFallida(f"merge: cambió len() {len(izq)} -> {len(res)}")
    return res


class SesionConTimeout(requests.Session):
    """Sesión que impone un timeout a toda petición que no traiga uno."""

    def request(self, method, url, **kw):
        if kw.get("timeout") is None:
            kw["timeout"] = TIMEOUT
        return super().request(method, url, **kw)


def con_reintentos(funcion, log, descripcion, reintentos=MAX_REINTENTOS):
    """Ejecuta `funcion` con hasta `reintentos` intentos y espera creciente."""
    for intento in range(1, reintentos + 1):
        try:
            return funcion()
        except Exception as e:
            log.warning("%s: intento %d/%d falló: %s: %s", descripcion, intento, reintentos, type(e).__name__, e)
            if intento == reintentos:
                raise
            time.sleep(5 * 2 ** (intento - 1))


def exigir_https(respuesta: requests.Response) -> None:
    """Falla si la petición o alguna redirección salió de HTTPS."""
    for r in [*respuesta.history, respuesta]:
        if not r.url.startswith("https://"):
            raise ValueError(f"redirección sin HTTPS: {r.url}")
