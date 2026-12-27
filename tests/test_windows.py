"""Pruebas de la normalización de la fase C."""

import numpy as np

from tess.injection import transit
from tess.preprocess import windows


def _curva(sigma=300.0, semilla=0):
    """Dos segmentos de 8 d separados 2 d, ruido blanco, con filas marcadas."""
    cad = np.concatenate([np.arange(8 * 720), 10 * 720 + np.arange(8 * 720)])
    n = len(cad)
    d = {"cadenceno": cad, "time": cad / 720, "segmento": np.repeat([0, 1], n // 2),
         "flux_ppm": np.random.default_rng(semilla).normal(0, sigma, n)}
    for b in windows.BANDERAS_INVALIDAS:
        d[b] = np.zeros(n, dtype=bool)
    d["f_fulguracion"][1000:1100] = True
    d["flux_ppm"][1000:1100] = 1e7
    return d


def test_ninguna_ventana_cruza_un_hueco_y_la_mascara_marca_lo_invalido():
    d = _curva()
    grupos = windows.agrupar(d)
    x, info = windows.ventanas(grupos, 100.0, 1e3)
    assert len(x) and np.isfinite(x).all()
    for w, i in zip(x, info):
        fin = i["t_inicio"] + 3
        assert (i["segmento"] == 0) == (i["t_inicio"] < 8)
        assert w[1].mean() >= 0.9 and (w[0][w[1] == 0] == 0).all()
        assert not w[1][int((fin - i["t_inicio"]) * 144):].any()
    assert x[:, 0].max() < 100        # las filas de fulguración no entran en ningún grupo


def test_agrupar_y_escalar_es_determinista():
    a, b = (windows.ventanas(windows.agrupar(_curva()), 100.0, 50.0)[0] for _ in range(2))
    np.testing.assert_array_equal(a, b)


def test_la_inversion_recupera_el_flujo_y_solo_se_recorta_hacia_arriba():
    grupos = windows.agrupar(_curva())
    sigma = windows.escalas(grupos)[0]
    x, info = windows.ventanas(grupos, sigma, 1.0)
    w, i = x[0], info[0]
    g = grupos[i["segmento"]]
    real, val = g["flujo"][:432] / sigma, w[1] == 1
    assert w[0].max() <= 1.0 and w[0].min() < -1.5
    libre = val & (real <= 1.0)
    assert np.abs(w[0][libre] * sigma - g["flujo"][:432][libre]).max() < 0.001 * sigma


def test_un_transito_conserva_su_profundidad_en_sigma():
    d = _curva(sigma=1e-6)
    limpio = windows.agrupar(d)
    d2 = _curva(sigma=1e-6)
    d2["flux_ppm"] = (1 + d2["flux_ppm"] * 1e-6) * transit.modelo(d2["time"], 4.0, 4, 5000) * 1e6 - 1e6
    x, _ = windows.ventanas(windows.agrupar(d2), 100.0, 1e3)
    assert abs(-x[:, 0].min() / (5000 / 100.0) - 1) < 0.01   # el tránsito (día 4) cae en alguna ventana
    assert len(limpio) == 2


def test_la_escala_no_cambia_al_inyectar():
    d = _curva()
    grupos = windows.agrupar(d)
    antes = windows.escalas(grupos)
    flujo = (1 + d["flux_ppm"] * 1e-6) * transit.modelo(d["time"], 4.0, 8, 25000, (0.3, 0.2)) * 1e6 - 1e6
    windows.agrupar(d, flujo)
    assert windows.escalas(windows.agrupar(d)) == antes   # inyectar no modifica la curva limpia
    np.testing.assert_array_equal(d["flux_ppm"], _curva()["flux_ppm"])


def test_profundidad_central_con_limbo():
    t = np.linspace(-0.2, 0.2, 401)
    for u in ((), (0.3, 0.2)):
        assert abs((1 - transit.modelo(t, 0.0, 4, 10000, u).min()) / 0.01 - 1) < 0.01
