"""Pruebas de las comprobaciones críticas del pipeline de adquisición."""

import numpy as np
import pandas as pd
import pytest
from astropy.io import fits

from tess.acquisition import download, inventory, partition, tic, util


def _linea(nombre):
    return f"curl -C - -L -o {nombre} {inventory.URL_ARCHIVO.format(archivo=nombre)}"


def test_regex_inventario():
    ejemplos = [
        ("tess2018234235059-s0002-0000000029754573-0121-s_lc.fits", 2, 29754573),
        ("tess2019112060037-s0011-0000000000001234-0143-s_lc.fits", 11, 1234),
        ("tess2025000000000-s0100-0000001234567890-0300-s_lc.fits", 100, 1234567890),
    ]
    filas, malas = inventory.parsear_script("#!/bin/sh\n" + "\n".join(_linea(n) for n, *_ in ejemplos))
    assert filas == [(t, s, n) for n, s, t in ejemplos]
    assert not malas


@pytest.mark.parametrize("nombre", [
    "tess2018234235059-s0002-0000000029754573-0121-s_tp.fits",
    "tess2018234235059-s0002-0000000029754573-0121-a_fast-lc.fits",
])
def test_regex_rechaza_otros_productos(nombre):
    filas, malas = inventory.parsear_script(_linea(nombre))
    assert not filas and len(malas) == 1


def test_lotes_reproducibles():
    ids = np.random.default_rng(0).choice(10**9, size=3500, replace=False)
    a = tic.partir_lotes(ids)
    b = tic.partir_lotes(ids[::-1])
    assert len(a) == 4 and max(map(len, a)) <= 1000
    assert all(np.array_equal(x, y) for x, y in zip(a, b))
    assert np.all(np.diff(np.concatenate(a)) > 0)


def test_lote_obsoleto_falla():
    lote = pd.DataFrame([[99, 1, 1, 1, 1, 1]], columns=tic.COLUMNAS)
    with pytest.raises(util.VerificacionFallida):
        tic.validar_lote(lote, [1, 2, 3], "lote")


def test_merge_que_duplica_falla():
    izq = pd.DataFrame({"tic": [1, 2]})
    der = pd.DataFrame({"tic": [1, 1], "x": [0, 1]})
    with pytest.raises(util.VerificacionFallida):
        util.merge_izquierdo(izq, der)


def test_estrella_en_un_solo_conjunto():
    n = 1000
    df = pd.DataFrame({
        "tic": np.arange(n),
        "grupo": np.where(np.arange(n) < 40, "toi_real", "sin_toi"),
        "estrato_tmag": np.random.default_rng(1).choice(["a", "b"], n),
        "variabilidad": np.random.default_rng(2).choice(partition.NIVELES, n),
    })
    proporciones = {"entrenamiento": 0.6, "validacion": 0.15, "calibracion": 0.15, "prueba": 0.1}
    res = partition.particionar(df, proporciones, 42)
    assert res.index.is_unique and len(res) == n and res.notna().all()
    assert res.equals(partition.particionar(df, proporciones, 42))
    assert set(res[df.grupo == "toi_real"]) == {"toi_real"}
    base = res[df.grupo == "sin_toi"]
    for nombre, p in proporciones.items():
        assert abs((base == nombre).mean() - p) <= 0.01


def _curva(ruta, ticid, sector):
    h0 = fits.PrimaryHDU()
    h0.header["TICID"], h0.header["SECTOR"] = ticid, sector
    cols = [fits.Column(name=c, format="D", array=np.ones(5)) for c in ("TIME", "PDCSAP_FLUX", "QUALITY")]
    h1 = fits.BinTableHDU.from_columns(cols)
    h1.header["TIMEDEL"] = 120 / 86400
    fits.HDUList([h0, h1]).writeto(ruta)


def test_validacion_fits(tmp_path):
    bueno = tmp_path / "ok.fits"
    _curva(bueno, 123, 2)
    download.validar_fits(bueno, 123, 2)
    with pytest.raises(ValueError, match="TICID"):
        download.validar_fits(bueno, 124, 2)
    vacio = tmp_path / "vacio.fits"
    vacio.write_bytes(b"")
    with pytest.raises(ValueError, match="vacío"):
        download.validar_fits(vacio, 123, 2)
