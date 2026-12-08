"""Hola mundo en Modal para la verificación V-05 (docs/web/plan.md, F0).

Comprueba: GPU T4 visible, arranque en frío, timeout de una petición HTTP larga, tamaño máximo del
cuerpo, y que con max_containers=1 + concurrencia una petición rápida entra mientras otra espera.

    .venv\\Scripts\\modal.exe deploy scripts/modal_hola.py
    .venv\\Scripts\\modal.exe app stop gapwise-hola        # al terminar, para no gastar créditos
"""

import time

import modal

app = modal.App("gapwise-hola")
imagen = modal.Image.debian_slim(python_version="3.12").pip_install("fastapi[standard]")


@app.cls(gpu="T4", image=imagen, max_containers=1, scaledown_window=60, timeout=600)
@modal.concurrent(max_inputs=8)
class Hola:
    @modal.enter()
    def arrancar(self):
        self.listo_desde = time.time()

    @modal.asgi_app()
    def web(self):
        import asyncio
        import subprocess

        from fastapi import FastAPI, Request

        api = FastAPI()

        @api.get("/hora")
        async def hora():
            return {"ahora": time.time(), "listo_desde": self.listo_desde}

        @api.get("/gpu")
        async def gpu():
            salida = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                                    capture_output=True, text=True)
            return {"gpu": salida.stdout.strip() or salida.stderr.strip()}

        @api.get("/dormir")
        async def dormir(s: float = 5):
            inicio = time.time()
            await asyncio.sleep(s)
            return {"durmio_s": round(time.time() - inicio, 1)}

        @api.post("/eco")
        async def eco(peticion: Request):
            cuerpo = await peticion.body()
            return {"bytes": len(cuerpo)}

        return api
