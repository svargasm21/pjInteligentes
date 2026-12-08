"""Despliegue del motor de Gapwise en Modal. Único módulo que importa `modal`. SOLO ESCRITO: no se ha desplegado.

Nombres de la API de Modal (docs/web/verificaciones.md, V-05, cliente 1.7.0):
- Verificados con el despliegue de `scripts/modal_hola.py`: `modal.App`, `Image.debian_slim(python_version=)`,
  `Image.pip_install`, `app.cls(gpu, image, max_containers, scaledown_window, timeout)`, `@modal.concurrent`,
  `@modal.enter`, `@modal.asgi_app`.
- POR VERIFICAR en F5 (marcados con [verificar]): `modal.Volume.from_name`, `modal.Secret.from_name`,
  `Image.env`, `Image.add_local_python_source`, el argumento `volumes=`/`secrets=` y `min_containers`.

Operador (ver docs/web/arquitectura.md §6):
    scripts/desplegar_modal.ps1   (sube pesos, descarga modelos y despliega)
"""

import os

import modal

GPU = os.environ.get("GAPWISE_MOTOR_GPU", "T4")  # se lee al desplegar
CALIENTE = int(os.environ.get("GAPWISE_MOTOR_CALIENTE", "0"))  # 1 solo durante la demo
REPOSO_S = 600  # mayor que el trabajo más largo (práctica, 180 s)

app = modal.App("gapwise-motor")
volumen = modal.Volume.from_name("gapwise-modelos", create_if_missing=True)  # [verificar]
imagen = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        # Dependencias del paquete (pyproject.toml) + extras gpu, voz y web
        "pydantic>=2.7,<3", "spacy>=3.7,<3.9", "errant==3.0.2", "numpy>=1.26", "pandas>=2.1",
        "scikit-learn>=1.4", "joblib>=1.3", "huggingface_hub>=0.23",
        "torch", "transformers>=4.51", "accelerate>=0.30", "bitsandbytes>=0.43",
        "faster-whisper>=1.1", "av>=12", "fastapi>=0.115", "uvicorn[standard]>=0.30", "httpx>=0.27",
        # Whisper (ctranslate2) en GPU necesita CUDA 12; torch puede traer otra versión
        "nvidia-cublas-cu12", "nvidia-cudnn-cu12==9.*",
    )
    .run_commands("python -m spacy download en_core_web_sm")
    .env(  # [verificar]
        {
            "LD_LIBRARY_PATH": "/usr/local/lib/python3.12/site-packages/nvidia/cublas/lib:"
            "/usr/local/lib/python3.12/site-packages/nvidia/cudnn/lib",
            "HF_HOME": "/modelos/hf",
            "GAPWISE_CACHE": "/tmp/gapwise-cache",
            "GAPWISE_ENTORNO": "produccion",
            "GAPWISE_MODELO_NIVEL": "/modelos/nivel/xlmr",
            "GAPWISE_MODELO_NIVEL_RESPALDO": "/modelos/nivel/roberta",
            "GAPWISE_WHISPER_MODELO": "large-v3",
            "GAPWISE_WHISPER_DISPOSITIVO": "cuda",
            "GAPWISE_LLM": "qwen",
            "GAPWISE_LLM_MODELO": "Qwen/Qwen3-8B",
        }
    )
    .add_local_python_source("gapwise")  # [verificar]
)


@app.cls(
    image=imagen,
    gpu=GPU,
    volumes={"/modelos": volumen},  # [verificar]
    secrets=[modal.Secret.from_name("gapwise-motor")],  # [verificar] define GAPWISE_MOTOR_SECRETO
    min_containers=CALIENTE,  # [verificar]
    max_containers=1,  # la cola en memoria exige un solo contenedor
    scaledown_window=REPOSO_S,
    timeout=600,
)
@modal.concurrent(max_inputs=16)  # sondeos mientras el hilo de GPU trabaja
class Motor:
    @modal.enter()
    def cargar(self):
        from gapwise.api.motor.modelos import cargar_servicios

        self.servicios = cargar_servicios()  # lee la configuración del entorno; arranca la cola al servir

    @modal.asgi_app()
    def web(self):
        from gapwise.api.motor.app import crear_app

        return crear_app(servicios=self.servicios)


@app.function(image=imagen, volumes={"/modelos": volumen}, timeout=3600)  # [verificar]
def preparar_modelos():
    """Descarga Whisper large-v3 y Qwen3 al volumen (una vez). Los pesos propios se suben con `modal volume put`."""
    from huggingface_hub import snapshot_download

    snapshot_download("Systran/faster-whisper-large-v3", cache_dir="/modelos/hf")
    snapshot_download("Qwen/Qwen3-8B", cache_dir="/modelos/hf")
    volumen.commit()
