"""Tránsitos de batman parametrizados por profundidad y duración (no por período y semieje)."""

import batman
import numpy as np

PERIODO_INTERNO = 1000.0  # solo para construir la órbita; se usa un único tránsito


def modelo(t: np.ndarray, t0: float, duracion_h: float, profundidad_ppm: float) -> np.ndarray:
    """Flujo relativo (1 fuera del tránsito). Disco uniforme y central: profundidad = rp²."""
    duracion = duracion_h / 24
    p = batman.TransitParams()
    p.t0, p.per, p.ecc, p.w, p.inc = 0.0, PERIODO_INTERNO, 0.0, 90.0, 90.0
    p.rp = float(np.sqrt(profundidad_ppm * 1e-6))
    p.a = (1 + p.rp) / np.sin(np.pi * duracion / PERIODO_INTERNO)  # duración de 1.º a 4.º contacto
    p.u, p.limb_dark = [], "uniform"
    res = np.ones(len(t))
    cerca = np.abs(t - t0) < duracion
    if cerca.any():
        tc = np.ascontiguousarray(t[cerca] - t0, dtype="float64")
        res[cerca] = batman.TransitModel(p, tc, fac=2e-4).light_curve(p)
    return res
