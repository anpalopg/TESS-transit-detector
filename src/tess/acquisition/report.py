"""Informe final en markdown a partir de los archivos generados."""

import json

import pandas as pd

from . import config, download, stars, toi

ORDEN = ["paso0", "paso1", "paso2", "paso3", "paso4", "paso5", "paso6", "paso7_prueba",
         "paso7_depuracion", "paso7_prototipo", "paso7_final", "paso8"]


def tabla_md(df: pd.DataFrame) -> str:
    fila = lambda xs: "| " + " | ".join(str(x).replace("|", "/") for x in xs) + " |"
    return "\n".join([fila(df.columns), fila(["---"] * len(df.columns)), *map(fila, df.values)])


def escribir_informe() -> None:
    cfg = config.leer_config()
    checks = pd.concat([pd.read_csv(config.CHECKS / f"{p}.csv", dtype=str)
                        for p in ORDEN if (config.CHECKS / f"{p}.csv").exists()], ignore_index=True)
    checks.columns = ["PASO", "COMPROBACIÓN", "ESPERADO", "OBTENIDO", "PASA/FALLA"]
    pendientes = [p for p in ORDEN if not (config.CHECKS / f"{p}.csv").exists()]
    s = [f"# Informe de adquisición (consulta {cfg['FECHA_CONSULTA']})",
         f"Pasos sin ejecutar: {', '.join(pendientes) or 'ninguno'}.",
         "## Comprobaciones y cifras (referencia vs. obtenido)", tabla_md(checks)]
    mixtas = config.MANIFESTS / "toi_mixtas.csv"
    if mixtas.exists():
        m = pd.read_csv(mixtas)
        g = m.groupby("clasificaciones").tic.agg(estrellas="size", tic=lambda t: " ".join(map(str, t)))
        s += [f"## TOI con clasificación mixta ({len(m)} estrellas)", tabla_md(g.reset_index())]
    if stars.ESTRELLAS.exists():
        e = pd.read_csv(stars.ESTRELLAS)
        n = pd.DataFrame({"columna": ["Tmag", "rad", "mass", "Teff", "logg"]})
        n["nulos"] = [int(e[c].isna().sum()) for c in n.columna]
        n["%"] = [f"{100 * e[c].isna().mean():.2f}" for c in n.columna]
        if "grupo" in e.columns:
            m = e[e.grupo.notna()]
            n["nulos en la muestra"] = [f"{int(m[c].isna().sum())} ({100 * m[c].isna().mean():.2f} %)" for c in n.columna]
        s += [f"## Nulos del TIC ({len(e)} candidatos)", tabla_md(n)]
    s.append("## Descarga")
    if download.MEDICION.exists():
        med = json.loads(download.MEDICION.read_text())
        s.append(f"Prueba de {med['nuevos_ok']} archivos: {med['segundos']} s, {med['mb_medio']:.2f} MB de media. "
                 f"Extrapolación a {cfg['N_FINAL']}: {med['extrapolacion_min']:.0f} min, "
                 f"{med['extrapolacion_gb']:.1f} GB.")
    if download.DESCARGAS.exists():
        d = pd.read_csv(download.DESCARGAS)
        err = d[d.estado == "error"]
        s.append(f"Estados: {d.estado.value_counts().to_dict()}.")
        s.append(tabla_md(err[["tic", "sector", "mensaje_error"]]) if len(err) else "Sin errores de descarga.")
    s += ["## Decisiones provisionales (revisar)",
          f"- CORTE_TMAG = {cfg['CORTE_TMAG']} (Tmag <= corte), aplicado a toda la muestra, también a toi_real.",
          f"- Estratos de magnitud {cfg['BORDES_TMAG']}, intervalos (a, b]; reparto igualado entre estratos.",
          f"- N_TOI_REAL = {cfg['N_TOI_REAL']}, igualado por magnitud y solo con clasificación única "
          f"{cfg['CLASES_TOI_REAL']} (sin FP, FA ni mixtas).",
          "- Terciles de variabilidad calculados con las estrellas sin TOI y aplicados también a toi_real."]
    config.INFORME.write_text("\n\n".join(s) + "\n")
    print(f"informe: {config.INFORME}")
