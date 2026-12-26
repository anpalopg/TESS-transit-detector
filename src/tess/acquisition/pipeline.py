"""Ejecución por pasos: python -m tess.acquisition.pipeline 0 1 2 ..."""

import sys

from . import candidates, download, inventory, partition, report, sample, stars, tic, toi

PASOS = {
    "0": inventory.paso0, "1": inventory.paso1, "2": toi.paso2, "3": candidates.paso3,
    "4": tic.paso4, "5": stars.paso5, "6": sample.paso6, "7prueba": download.prueba_20,
    "7": download.paso7, "8": partition.paso8, "informe": report.escribir_informe,
}

if __name__ == "__main__":
    for paso in sys.argv[1:]:
        PASOS[paso]()
