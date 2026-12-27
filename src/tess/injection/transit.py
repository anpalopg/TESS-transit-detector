"""Tránsitos de batman parametrizados por profundidad y duración (no por período y semieje)."""

import batman
import numpy as np

PERIODO_INTERNO = 1000.0  # solo para construir la órbita; se usa un único tránsito


def modelo(t: np.ndarray, t0: float, duracion_h: float, profundidad_ppm: float, u: tuple = ()) -> np.ndarray:
    """Flujo relativo (1 fuera del tránsito), central. `u` = coeficientes cuadráticos de limbo (vacío: uniforme).

    La profundidad es la del centro del tránsito (aproximación de planeta pequeño si hay limbo).
    """
    duracion = duracion_h / 24
    p = batman.TransitParams()
    p.t0, p.per, p.ecc, p.w, p.inc = 0.0, PERIODO_INTERNO, 0.0, 90.0, 90.0
    brillo_medio = 1 - u[0] / 3 - u[1] / 6 if len(u) else 1.0  # respecto al centro del disco
    p.rp = float(np.sqrt(profundidad_ppm * 1e-6 * brillo_medio))
    p.a = (1 + p.rp) / np.sin(np.pi * duracion / PERIODO_INTERNO)  # duración de 1.º a 4.º contacto
    p.u, p.limb_dark = (list(u), "quadratic") if len(u) else ([], "uniform")
    res = np.ones(len(t))
    cerca = np.abs(t - t0) < duracion
    if cerca.any():
        tc = np.ascontiguousarray(t[cerca] - t0, dtype="float64")
        res[cerca] = batman.TransitModel(p, tc, fac=2e-4).light_curve(p)
    return res
