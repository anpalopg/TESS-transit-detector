"""Fase B, paso 8: rama de la línea base clásica (wotan biweight). No alimenta a la TCN."""

import numpy as np
from wotan import flatten

from . import clean

VENTANAS_DIAS = [0.5, 1.0, 2.0, 3.0]


def aplanar(df, ventana: float, segmentos=None) -> np.ndarray:
    """Flujo aplanado en ppm. Solo entran filas válidas; el resto queda en NaN.

    Cada segmento se aplana por separado, así que la ventana nunca cruza un hueco.
    """
    bueno = clean.valido(df).to_numpy()
    seg = df.segmento.to_numpy()
    t = df.time.to_numpy()
    flujo = 1 + df.flux_ppm.to_numpy() / 1e6
    plano = np.full(len(df), np.nan)
    for s in np.unique(seg[bueno]) if segmentos is None else segmentos:
        m = bueno & (seg == s)
        if m.sum() > 1:
            res = flatten(t[m], flujo[m], method="biweight", window_length=ventana,
                          edge_cutoff=0, break_tolerance=0, return_trend=False)
            plano[m] = (res - 1) * 1e6
    return plano
