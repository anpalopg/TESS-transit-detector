"""Rutas del proyecto y configuración persistida en data/manifests/config.json."""

import json
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
DATA = RAIZ / "data"
CURVAS = DATA / "raw" / "lightcurves"
CATALOGOS = DATA / "raw" / "catalogs"
SCRIPTS = CATALOGOS / "scripts_sector"
LOTES_TIC = CATALOGOS / "tic_lotes"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
MANIFESTS = DATA / "manifests"
LOGS = MANIFESTS / "logs"
CHECKS = MANIFESTS / "checks"
INFORME = RAIZ / "reports" / "informe_adquisicion.md"
CONFIG_JSON = MANIFESTS / "config.json"

CONFIG_INICIAL = {
    "SECTORES": [2, 11, 20, 27, 29, 37, 43, 48, 63, 64, 75, 78, 87, 92, 97, 100],
    "SEMILLA": 42,
    "N_SIN_TOI_POR_SECTOR": 1000,
    "N_FINAL": 5000,
    "N_TOI_REAL": 200,
    "CLASES_TOI_REAL": ["CP", "KP", "PC", "APC"],
    "CORTE_TMAG": 13,
    "BORDES_TMAG": [0, 9, 10, 11, 12, 13],
    "ETAPAS": {"depuracion": 200, "prototipo": 2000, "final": 5000},
    "PARTICION": {"entrenamiento": 0.60, "validacion": 0.15, "calibracion": 0.15, "prueba": 0.10},
}


def crear_carpetas() -> None:
    """Crea la estructura de data/ y reports/."""
    for d in (CURVAS, SCRIPTS, LOTES_TIC, INTERIM, PROCESSED, LOGS, CHECKS, INFORME.parent):
        d.mkdir(parents=True, exist_ok=True)


def guardar_config(cfg: dict) -> None:
    """Escribe config.json de forma atómica."""
    tmp = CONFIG_JSON.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(CONFIG_JSON)


def leer_config() -> dict:
    """Lee config.json."""
    return json.loads(CONFIG_JSON.read_text())


def inicializar_config() -> dict:
    """Escribe config.json si no existe (conserva FECHA_CONSULTA al repetir)."""
    crear_carpetas()
    if not CONFIG_JSON.exists():
        guardar_config({**CONFIG_INICIAL, "FECHA_CONSULTA": date.today().isoformat()})
    return leer_config()
