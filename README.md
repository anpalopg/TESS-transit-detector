# TESS-transit-detector
Detección de tránsitos planetarios en curvas de luz de TESS con aprendizaje automático

<div align="center">

![Python](https://img.shields.io/badge/python-3.12+-blue.svg?style=for-the-badge&logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-TCN-red.svg?style=for-the-badge&logo=pytorch&logoColor=white)
![MAST](https://img.shields.io/badge/NASA-MAST%20%7C%20TESS-orange.svg?style=for-the-badge)

**Proyecto de investigación — Universidad Libre**

[Descripción](#-descripción) • [Instalación](#-instalación-y-setup) • [Arquitectura](#️-arquitectura) • [Documentación](#-documentación)

</div>

---

## 📋 Tabla de Contenidos

1. [📖 Descripción](#-descripción)
2. [✨ Características](#-características)
3. [🏗️ Arquitectura](#️-arquitectura)
4. [📦 Requisitos](#-requisitos)
5. [🚀 Instalación y Setup](#-instalación-y-setup)
6. [⚙️ Configuración de Entorno](#️-configuración-de-entorno)
7. [📁 Estructura del Proyecto](#-estructura-del-proyecto)
8. [📚 Documentación](#-documentación)
9. [🔒 Seguridad](#-seguridad)
10. [🚧 Estado del proyecto](#️-estado-del-proyecto)

---

## 📖 Descripción

**TESS-transit-detector** es un proyecto para detectar tránsitos planetarios en las curvas de luz de la misión TESS (*Transiting Exoplanet Survey Satellite*), con atención especial a estrellas variables y a tránsitos únicos.

El enfoque combina un modelo auto-supervisado que aprende el comportamiento normal del flujo de cada estrella con árboles de decisión que clasifican los eventos anómalos. El umbral de falsas alarmas se calibra por estrella y se evalúa con tránsitos sintéticos inyectados, de modo que la verdad de cada evento es conocida.

Los datos son curvas de luz públicas de 2 minutos (SPOC) obtenidas de MAST. Las etiquetas salen de catálogos que ya existen (TOI y TIC), por lo que no se requiere etiquetado manual.

---

## ✨ Características

- 🛰️ **Datos reales de TESS**: curvas de luz SPOC de 2 minutos, consultadas a MAST con `astroquery`.
- 🏷️ **Etiquetas de catálogos**: tabla TOI del NASA Exoplanet Archive (consulta TAP con `pyvo`) y catálogo TIC (magnitud, radio, masa, temperatura y gravedad).
- 📋 **Inventario reproducible**: un `manifest` con una fila por estrella, que registra su origen, su clasificación TOI y sus parámetros estelares.
- ♻️ **Descargas reanudables**: el catálogo TIC se consulta por lotes ordenados, de forma que un fallo no obliga a repetir lo ya descargado.
- 🧪 **Validación con inyecciones** *(planificado)*: tránsitos sintéticos con `batman` para medir qué fracción recupera cada método.
- 📊 **Evaluación por estrella** *(planificado)*: calibración del umbral de falsas alarmas y resultados estratificados por magnitud y variabilidad.

---

## 🏗️ Arquitectura

```text
MAST (curvas SPOC 2 min)      NASA Exoplanet Archive (TOI)      MAST (catálogo TIC)
          │                              │                              │
          └──────────────┬───────────────┴──────────────┬───────────────┘
                         ▼                              ▼
                 Inventario del sector          Cruce por TIC ID
                         └───────────────┬──────────────┘
                                         ▼
                          manifest (una fila por estrella)
                                         │
                                         ▼
                      Muestra y partición por estrella (TIC ID)
                                         │
                                         ▼
                        Descarga de curvas de luz (_lc.fits)
                                         │
                                         ▼
                  Limpieza y normalización por segmento (wotan)
                                         │
                                         ▼
                   Inyección de tránsitos (batman) ── después de dividir
                                         │
                                         ▼
                 TCN auto-supervisada  →  árboles (LightGBM)  →  SHAP
                                         │
                                         ▼
                      Calibración del umbral y evaluación
```

Los datos fluyen en una sola dirección: `data/raw → data/interim → data/processed`. Lo descargado nunca se modifica.

> La partición en entrenamiento, validación, calibración y prueba se hace **por estrella** y **antes** de inyectar cualquier tránsito, para evitar fuga de datos entre conjuntos.

---

## 📦 Requisitos

### Dependencias del Sistema

- 🐍 **Python 3.12 o superior**
- 📦 **uv** para gestionar el entorno y las dependencias
- 🌐 **Conexión a internet** para consultar MAST y el NASA Exoplanet Archive
- 💾 **Espacio en disco**: cada curva de luz de 2 minutos pesa unos 2 MB; 5 000 estrellas son unos 10 GB
- 🖥️ **GPU opcional**: `torch` puede usar CUDA o MPS (Apple Silicon) para el entrenamiento

Las dependencias están declaradas en [`pyproject.toml`](pyproject.toml) y fijadas en [`uv.lock`](uv.lock). Las principales son `astropy`, `astroquery`, `lightkurve`, `pyvo`, `pandas`, `batman-package`, `wotan`, `celerite2`, `torch`, `lightgbm`, `scikit-learn` y `shap`.

---

## 🚀 Instalación y Setup

### 1. Clonar el Repositorio

```bash
git clone https://github.com/anpalopg/TESS-transit-detector.git
cd TESS-transit-detector
```

### 2. Crear Entorno Virtual e Instalar Dependencias

```bash
uv sync
```

### 3. Activar el Entorno Virtual

**En Linux/macOS:**

```bash
source .venv/bin/activate
```

**En Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

### 4. Ejecutar el Proyecto

Por ahora el trabajo se hace en el notebook [`preprocess.ipynb`](src/tess/notebooks/preprocess.ipynb). Ábrelo con el intérprete de `.venv` como kernel y ejecútalo de arriba abajo.

> El notebook calcula la raíz del proyecto con `Path.cwd().parents[2]`, así que debe ejecutarse con el directorio de trabajo en `src/tess/notebooks`.

El notebook realiza, en orden:

1. Consulta la tabla TOI por TAP y revisa sus columnas y valores nulos.
2. Consulta en MAST las curvas SPOC de 2 minutos del sector 1.
3. Descarga el catálogo TIC por lotes en `data/raw/catalogs/tic_lotes/`.
4. Cruza TOI y TIC con el inventario y conserva solo los archivos `_lc.fits`.

---

## ⚙️ Configuración de Entorno

El proyecto **no necesita claves de API ni variables de entorno**: MAST y el NASA Exoplanet Archive son de acceso público.

Los parámetros que fijan una ejecución (sector, corte de magnitud, tamaño de lote, semilla) están por ahora al principio del notebook. Se trasladarán a un archivo de configuración cuando el código pase a módulos.

---

## 📁 Estructura del Proyecto

```text
TESS-transit-detector/
├── data/                       # no se versiona (ver .gitignore)
│   ├── raw/
│   │   ├── lightcurves/        # curvas FITS tal como se descargan
│   │   └── catalogs/           # TOI, TCE/CDPP y TIC por lotes
│   ├── interim/                # curvas limpias y normalizadas
│   ├── processed/              # ventanas para los modelos
│   └── manifests/              # inventario por sector
├── reports/
│   └── figures/                # figuras del artículo
├── src/
│   └── tess/
│       ├── acquisition/        # descarga y construcción del manifest
│       ├── preprocess/         # limpieza y normalización
│       ├── injection/          # inyección de tránsitos con batman
│       ├── notebooks/
│       │   └── preprocess.ipynb
│       └── __init__.py
├── LICENSE
├── pyproject.toml
├── README.md
└── uv.lock
```

Los directorios `acquisition/`, `preprocess/` e `injection/` existen pero todavía no contienen código.

---

## 📚 Documentación

### Flujo Principal

1. **Inventario**: consulta MAST por sector, proveedor (SPOC), tipo (serie de tiempo) y cadencia de 2 minutos.
2. **Etiquetas**: obtiene los TOI y sus clasificaciones (`CP`, `KP`, `PC`, `APC`, `FP`, `FA`) del NASA Exoplanet Archive.
3. **Parámetros estelares**: consulta el TIC por lotes para obtener `Tmag`, `rad`, `mass`, `Teff` y `logg`.
4. **Muestra y partición** *(en diseño)*: asignación única por TIC ID, con etapas anidadas de depuración, prototipo y final.
5. **Descarga, limpieza, inyección, modelo y evaluación** *(planificado)*.

### Datos del sector 1 (verificados)

| Concepto | Valor |
|---|---|
| Curvas SPOC de 2 min (`_lc.fits`) | 15 889 |
| Estrellas con al menos un TOI | 194 |
| Filas descartadas por ser `_tp.fits` | 9 |
| Tamaño de cada curva de luz | ≈ 2 MB |

El inventario de MAST coincide estrella por estrella con el script oficial `tesscurl_sector_1_lc.sh` de las [descargas masivas de TESS](https://archive.stsci.edu/tess/bulk_downloads/bulk_downloads_ffi-tp-lc-dv.html).

### Recursos Útiles

- Notebook de preprocesado: [`preprocess.ipynb`](src/tess/notebooks/preprocess.ipynb)
- [MAST — API de consultas](https://mast.stsci.edu/api/v0/_services.html)
- [NASA Exoplanet Archive — servicio TAP](https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html)
- [Descargas masivas de TESS](https://archive.stsci.edu/tess/bulk_downloads/bulk_downloads_ffi-tp-lc-dv.html)
- [Datos de TESS en AWS](https://registry.opendata.aws/mast-tess/)

### Notas metodológicas

- Las estrellas que no están en un catálogo **no** son negativos verificados. Los resultados se reportan como *falsas alarmas sobre estrellas sin candidatos conocidos*.
- Las estrellas con TOI se excluyen del entrenamiento o se enmascaran sus tránsitos, y un grupo de ellas se reserva como casos reales de prueba.
- La columna `sectors` de la tabla TOI está vacía en todas sus filas, por lo que el sector se obtiene de MAST y no del catálogo.

---

## 🔒 Seguridad

- No se necesitan credenciales. Si en el futuro se añaden, deben leerse de variables de entorno y nunca guardarse en el repositorio.
- Todas las consultas usan HTTPS y las peticiones de red deben llevar un tiempo de espera.
- El directorio `data/` está excluido del control de versiones.
- Mantén las dependencias actualizadas y revisa las alertas de vulnerabilidades antes de compartir el entorno.

---

## 🚧 Estado del proyecto

Este repositorio está en desarrollo temprano.

**Hecho**
- Estructura de directorios del proyecto.
- Inventario del sector 1 con clasificación TOI y parámetros TIC.

**En curso**
- Diseño de la muestra y de la partición por estrella.

**Pendiente**
- Descarga de curvas de luz con reanudación y registro.
- Limpieza y normalización, verificadas con tránsitos inyectados.
- Entrenamiento de la TCN y de los árboles de decisión.
- Calibración del umbral y evaluación por estrato.
- Paso del código del notebook a módulos con pruebas.

---

## 👤 Contacto y Autor

**anpalopg — Universidad Libre**

Si encuentras un error o quieres colaborar, abre un issue en el repositorio.

---

## 📄 Licencia

Este proyecto se distribuye bajo la licencia MIT. Consulta [`LICENSE`](LICENSE) para conocer las condiciones.
