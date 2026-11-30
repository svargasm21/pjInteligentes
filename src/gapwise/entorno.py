"""Deteccion del entorno (local, Colab, Kaggle), secretos, GPU y carpetas.

Adaptado de las utilidades del notebook del curso `00-colab-y-kaggle.ipynb`.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

EN_COLAB = "google.colab" in sys.modules
EN_KAGGLE = "KAGGLE_KERNEL_RUN_TYPE" in os.environ

if EN_COLAB:
    ENTORNO = "Colab"
elif EN_KAGGLE:
    ENTORNO = "Kaggle (" + os.environ["KAGGLE_KERNEL_RUN_TYPE"] + ")"
else:
    ENTORNO = "local"

# Raiz del repositorio: src/gapwise/entorno.py -> ../../
RAIZ_REPO = pathlib.Path(__file__).resolve().parents[2]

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


def ruta_datos() -> pathlib.Path:
    """Carpeta con los datos que no entran al repo (FCE, CSV consolidado, EGP en caché).

    Orden: variable GAPWISE_DATOS; Kaggle (/kaggle/input/<dataset>); Colab (Drive);
    local (carpeta hermana ../Gapwise del workspace).
    """
    var = os.environ.get("GAPWISE_DATOS")
    if var:
        return pathlib.Path(var)
    if EN_KAGGLE:
        return pathlib.Path("/kaggle/input") / DATASET_KAGGLE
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
