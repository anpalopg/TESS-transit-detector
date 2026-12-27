"""Pruebas de la limpieza de la fase B."""

import time

import numpy as np
import pandas as pd
from astropy.io import fits

from tess.preprocess import classic, clean


def _curva(n=900):
    """Dos segmentos: 0 a 1,25 d y 3 a 4,25 d (hueco de 1,75 d), cadencia de 2 min."""
    t = np.concatenate([np.arange(n) / 720, 3 + np.arange(n) / 720])
    df = pd.DataFrame({"cadenceno": np.arange(len(t)), "time": t, "flux": 1000.0 + np.sin(t),
                       "flux_err": 1.0, "quality": 0})
    df.loc[10, "flux"] = np.nan
    df.loc[20, "time"] = np.nan
    df.loc[30, "quality"] = 8
    df.loc[40, "quality"] = 8192   # solo se marca, no se descarta
    return df


def test_no_se_pierde_ninguna_fila():
    df = _curva()
    assert len(clean.marcar(df)) == len(df)


def test_dos_ejecuciones_dan_lo_mismo():
    a, b = clean.marcar(_curva()), clean.marcar(_curva())
    pd.testing.assert_frame_equal(a, b)


def test_banderas_segmentos_y_embudo():
    df = clean.marcar(_curva())
    assert df.f_nan_flujo[10] and df.f_nan_tiempo[20] and df.f_calidad[30]
    assert df.f_busqueda_excluida[40] and not df.f_calidad[40]
    assert set(df.segmento[df.segmento >= 0]) == {0, 1}
    assert df.f_rampa.sum() > 0 and (df.t_desde_inicio[df.f_rampa] < clean.PARAMS["RAMPA_INICIO_DIAS"]).all()
    e = clean.embudo(df)
    assert e["total"] == e["quedan"] + sum(v for k, v in e.items() if k.startswith("quita_"))
    assert e["quedan"] == clean.valido(df).sum()


def test_segmento_corto_se_marca():
    df = _curva()
    df = df[(df.time < 1.3) | (df.time > 4.0)].reset_index(drop=True)   # el segundo queda de 0,3 d
    m = clean.marcar(df)
    assert m.f_segmento_corto[m.time > 4.0].all() and not m.f_segmento_corto[m.time < 1.3].any()


def test_leer_curva_conserva_todas_las_filas(tmp_path):
    n = 50
    cols = [fits.Column(name=c, format=f, array=np.arange(n, dtype=d))
            for c, f, d in [("CADENCENO", "J", "int32"), ("TIME", "D", "float64"), ("PDCSAP_FLUX", "E", "float32"),
                            ("PDCSAP_FLUX_ERR", "E", "float32"), ("QUALITY", "J", "int32")]]
    ruta = tmp_path / "lc.fits"
    fits.HDUList([fits.PrimaryHDU(), fits.BinTableHDU.from_columns(cols)]).writeto(ruta)
    df = clean.leer_curva(ruta)
    assert len(df) == n and df.time.dtype == "float64" and df.quality.dtype == "int64"


def _ruidosa():
    """Dos segmentos limpios con ruido blanco de 200 ppm."""
    t = np.concatenate([np.arange(900) / 720, 3 + np.arange(900) / 720])
    flujo = 1000 * (1 + 2e-4 * np.random.default_rng(0).standard_normal(len(t)))
    return pd.DataFrame({"cadenceno": np.round(t * 720).astype("int64"), "time": t, "flux": flujo,
                         "flux_err": 1.0, "quality": 0})


def test_transito_conserva_profundidad():
    df = _ruidosa()
    df.loc[400:459, "flux"] *= 0.99   # 2 h al 1 %
    res = clean.limpiar(df)
    assert not res.f_fulguracion[400:460].any()
    fuera = res.flux_ppm[200:380].median()
    assert abs((fuera - res.flux_ppm[400:460].median()) - 10000) < 100


def test_una_caida_nunca_es_fulguracion():
    df = _ruidosa()
    df.loc[500:509, "flux"] *= 0.98
    df.loc[1200:1205, "flux"] *= 1.02
    res = clean.limpiar(df)
    assert res.f_fulguracion[1200:1206].all()
    _, resid, _ = clean.residuo_paso_alto(res)
    marcadas = res.f_fulguracion[clean.valido(res.drop(columns="f_fulguracion"))].to_numpy()
    assert (resid[marcadas] > 0).all() and not res.f_fulguracion[500:510].any()


def test_detrending_no_usa_filas_marcadas():
    res = clean.limpiar(_ruidosa())
    res.loc[700:705, "f_fulguracion"] = True
    otra = res.copy()
    otra.loc[700:705, "flux_ppm"] = 1e6
    a, b = classic.aplanar(res, 0.5), classic.aplanar(otra, 0.5)
    np.testing.assert_array_equal(a, b)
    assert np.isnan(a[700:706]).all() and len(a) == len(res)


def test_npz_determinista_y_sin_perder_filas(tmp_path):
    res = clean.limpiar(_ruidosa())
    arrays = {c: res[c].to_numpy() for c in ("time", "flux_ppm", "f_fulguracion")}
    a = clean.guardar_npz(tmp_path / "a.npz", arrays, {"k": 1})
    time.sleep(2.1)   # el zip normal guardaría otra hora
    assert a == clean.guardar_npz(tmp_path / "b.npz", arrays, {"k": 1})
    assert len(np.load(tmp_path / "a.npz")["time"]) == len(_ruidosa())


def test_transito_profundo_no_se_marca_como_fulguracion():
    df = _ruidosa()
    df.loc[400:489, "flux"] *= 0.975   # 3 h al 2,5 %
    res = clean.limpiar(df)
    assert not res.f_fulguracion[400:490].any()


def test_en_una_pulsante_no_se_marcan_fulguraciones():
    df = _ruidosa()
    df["flux"] *= 1 + 0.3 * np.sin(2 * np.pi * df.time / 0.5)
    df.loc[1200:1205, "flux"] *= 1.5
    assert clean.amplitud(clean.normalizar(clean.marcar(df))) > 0.2
    assert not clean.limpiar(df).f_fulguracion.any()
