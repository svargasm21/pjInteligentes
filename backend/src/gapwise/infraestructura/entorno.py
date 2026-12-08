"""Deteccion del entorno (local, Colab, Kaggle), secretos, GPU y carpetas.

Adaptado de las utilidades del notebook del curso `00-colab-y-kaggle.ipynb`.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

# Kaggle se revisa primero: sus imágenes traen el módulo `google.colab` instalado, así que
# "google.colab" in sys.modules no basta para saber que se está en Colab.
EN_KAGGLE = (
    "KAGGLE_KERNEL_RUN_TYPE" in os.environ
    or "KAGGLE_URL_BASE" in os.environ
    or pathlib.Path("/kaggle/working").exists()
)
EN_COLAB = not EN_KAGGLE and (
    "COLAB_RELEASE_TAG" in os.environ or "google.colab" in sys.modules
)

if EN_KAGGLE:
    ENTORNO = "Kaggle (" + os.environ.get("KAGGLE_KERNEL_RUN_TYPE", "?") + ")"
elif EN_COLAB:
    ENTORNO = "Colab"
else:
    ENTORNO = "local"

# Raiz del repositorio: backend/src/gapwise/infraestructura/entorno.py
RAIZ_REPO = pathlib.Path(__file__).resolve().parents[4]

# Nombre del dataset de Kaggle donde se suben los datos (FCE, CSV del companero).
DATASET_KAGGLE = os.environ.get("GAPWISE_DATASET_KAGGLE", "gapwise-datos")


def secreto(nombre: str) -> str | None:
    """Lee una clave de los secretos de Colab, de Kaggle o de una variable de entorno."""
    try:
        from google.colab import userdata  # type: ignore

        return userdata.get(nombre)
    except Exception:
        pass
    try:
        from kaggle_secrets import UserSecretsClient  # type: ignore

        return UserSecretsClient().get_secret(nombre)
    except Exception:
        pass
    return os.environ.get(nombre)


def enmascarar(valor: str | None) -> str:
    """Nunca imprimas una clave; muestra solo los ultimos 4 caracteres."""
    return "(no está)" if not valor else "…" + valor[-4:]


def describir_gpu() -> dict:
    """Imprime y devuelve lo que ven nvidia-smi y PyTorch."""
    info: dict = {"nvidia_smi": None, "torch_cuda": False, "gpus": []}
    if shutil.which("nvidia-smi"):
        salida = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True,
            text=True,
        ).stdout.strip()
        info["nvidia_smi"] = salida or None
        print("nvidia-smi ve:", salida or "(nada)")
    else:
        print("nvidia-smi no existe: esta máquina no tiene GPU de NVIDIA.")
    try:
        import torch  # type: ignore
    except ImportError:
        print("PyTorch no está instalado aquí.")
        return info
    if torch.cuda.is_available():
        info["torch_cuda"] = True
        for i in range(torch.cuda.device_count()):
            props = torch.cuda.get_device_properties(i)
            info["gpus"].append({"nombre": props.name, "memoria_gb": round(props.total_memory / 1e9, 1)})
            print(f"PyTorch usa cuda:{i}: {props.name}, {props.total_memory / 1e9:.1f} GB")
    else:
        print("PyTorch no ve GPU: el código correrá en CPU.")
    return info


def carpeta_del_proyecto(nombre: str = "gapwise-salidas", usar_drive: bool = False) -> pathlib.Path:
    """Carpeta donde se guardan resultados que deben sobrevivir a la sesión."""
    if EN_COLAB and usar_drive:
        from google.colab import drive  # type: ignore

        drive.mount("/content/drive")
        base = pathlib.Path("/content/drive/MyDrive")
    elif EN_COLAB:
        base = pathlib.Path("/content")
    elif EN_KAGGLE:
        base = pathlib.Path("/kaggle/working")
    else:
        base = RAIZ_REPO / "salidas"
        nombre = ""
    carpeta = base / nombre if nombre else base
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


_MARCADORES_DATOS = ("_fce-released-dataset-1.1", "dataframe_CEFR_consolidated.csv")


def _buscar_datos_kaggle(raiz: pathlib.Path = pathlib.Path("/kaggle/input")) -> pathlib.Path:
    """Busca el dataset de datos en /kaggle/input, sea cual sea la ruta donde Kaggle lo monte.

    Kaggle monta los datasets en /kaggle/input/<nombre>, pero algunas versiones agregan
    niveles (por ejemplo /kaggle/input/datasets/<usuario>/<nombre>). Se prueba primero el
    nombre esperado y después cualquier carpeta (hasta 3 niveles) que tenga los archivos.
    """
    por_defecto = raiz / DATASET_KAGGLE
    if not raiz.exists():
        return por_defecto
    candidatas = [por_defecto]
    for patron in ("*", "*/*", "*/*/*"):
        candidatas += [p for p in raiz.glob(patron) if p.is_dir()]
    for c in candidatas:
        if any((c / m).exists() for m in _MARCADORES_DATOS):
            return c
    return por_defecto


def ruta_datos() -> pathlib.Path:
    """Carpeta con los datos que no entran al repo (FCE, CSV consolidado, EGP en caché).

    Orden: variable GAPWISE_DATOS; Kaggle (/kaggle/input/<dataset>); Colab (Drive);
    local (carpeta hermana ../Gapwise del workspace).
    """
    var = os.environ.get("GAPWISE_DATOS")
    if var:
        return pathlib.Path(var)
    if EN_KAGGLE:
        return _buscar_datos_kaggle()
    if EN_COLAB:
        return pathlib.Path("/content/drive/MyDrive/Gapwise")
    return RAIZ_REPO.parent / "Gapwise"


def ruta_cache() -> pathlib.Path:
    """Carpeta escribible para cachés (EGP descargado, modelos joblib)."""
    var = os.environ.get("GAPWISE_CACHE")
    if var:
        carpeta = pathlib.Path(var)
    elif EN_KAGGLE:
        carpeta = pathlib.Path("/kaggle/working/cache")
    elif EN_COLAB:
        carpeta = pathlib.Path("/content/cache")
    else:
        carpeta = RAIZ_REPO / "cache"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta
