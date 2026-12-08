"""Backends del LLM detras de una interfaz minima.

- QwenLocal: Qwen3-8B (u otro modelo de chat) con transformers, en 4 bits NF4 para la T4.
- LLMFalso: respuestas fijas para pruebas en CPU.

Notas para la T4: no tiene bfloat16 (computo en float16) y no soporta flash-attention 2
(se usa la atencion "sdpa").
"""

from __future__ import annotations

import re
import time
from typing import Callable, Protocol, Sequence

Mensajes = list[dict[str, str]]

MODELO_POR_DEFECTO = "Qwen/Qwen3-8B"
MODELOS_RESPALDO = ("Qwen/Qwen2.5-7B-Instruct", "Qwen/Qwen3-4B")

# Muestreo recomendado por Qwen para el modo sin razonamiento.
MUESTREO_QWEN3 = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0}

_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)


class LLM(Protocol):
    nombre: str

    def generar(self, mensajes: Mensajes, max_tokens: int = 1024, temperatura: float | None = None) -> str: ...


def es_degenerada(texto: str, min_palabras: int = 40) -> bool:
    """Salida vacia o repetitiva (riesgo conocido al correr en float16)."""
    if not texto or not texto.strip():
        return True
    palabras = texto.split()
    if len(palabras) < min_palabras:
        return False
    if len(set(palabras)) / len(palabras) < 0.15:
        return True
    # Un mismo 6-grama repetido muchas veces.
    conteo: dict[tuple, int] = {}
    for i in range(len(palabras) - 5):
        g = tuple(palabras[i : i + 6])
        conteo[g] = conteo.get(g, 0) + 1
    return max(conteo.values()) >= 6


def limpiar_salida(texto: str) -> str:
    return _THINK.sub("", texto).strip()


class LLMFalso:
    """Devuelve respuestas predefinidas en orden (o las calcula con una funcion)."""

    def __init__(self, respuestas: Sequence[str] | Callable[[Mensajes], str], nombre: str = "llm-falso"):
        self.nombre = nombre
        self._respuestas = respuestas if callable(respuestas) else list(respuestas)
        self.llamadas: list[Mensajes] = []

    def generar(self, mensajes: Mensajes, max_tokens: int = 1024, temperatura: float | None = None) -> str:
        self.llamadas.append(mensajes)
        if callable(self._respuestas):
            return self._respuestas(mensajes)
        if not self._respuestas:
            raise RuntimeError("LLMFalso se quedó sin respuestas")
        return self._respuestas.pop(0)


class QwenLocal:
    """Modelo de chat local con transformers; carga perezosa en el primer uso."""

    def __init__(
        self,
        nombre_modelo: str = MODELO_POR_DEFECTO,
        cuantizar_4bit: bool = True,
        device_map: str | dict = "auto",
        enable_thinking: bool = False,
        muestreo: dict | None = None,
        repetition_penalty: float = 1.05,
        tokenizer=None,
        modelo=None,
    ):
        self.nombre = nombre_modelo
        self.cuantizar_4bit = cuantizar_4bit
        self.device_map = device_map
        self.enable_thinking = enable_thinking
        self.muestreo = dict(muestreo or MUESTREO_QWEN3)
        self.repetition_penalty = repetition_penalty
        self.tokenizer = tokenizer
        self.modelo = modelo
        self.segundos_carga: float | None = None
        self.ultima: dict = {}

    # ------------------------------------------------------------------ carga
    def cargar(self) -> None:
        if self.modelo is not None and self.tokenizer is not None:
            return
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

        inicio = time.time()
        kwargs: dict = {"device_map": self.device_map, "attn_implementation": "sdpa"}
        if self.cuantizar_4bit:
            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_use_double_quant=True,
            )
        else:
            # transformers >= 4.56 usa `dtype`; las versiones anteriores, `torch_dtype`.
            import transformers

            mayor, menor = (int(x) for x in transformers.__version__.split(".")[:2])
            kwargs["dtype" if (mayor, menor) >= (4, 56) else "torch_dtype"] = torch.float16
        self.tokenizer = AutoTokenizer.from_pretrained(self.nombre)
        self.modelo = AutoModelForCausalLM.from_pretrained(self.nombre, **kwargs)
        self.modelo.eval()
        self.segundos_carga = round(time.time() - inicio, 1)

    # --------------------------------------------------------------- prompt
    def texto_prompt(self, mensajes: Mensajes) -> str:
        return self.tokenizer.apply_chat_template(
            mensajes,
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=self.enable_thinking,
        )

    # ------------------------------------------------------------- generar
    def generar(self, mensajes: Mensajes, max_tokens: int = 1024, temperatura: float | None = None) -> str:
        self.cargar()
        import torch

        texto = self.texto_prompt(mensajes)
        entradas = self.tokenizer([texto], return_tensors="pt").to(self.modelo.device)
        muestreo = dict(self.muestreo)
        if temperatura is not None:
            muestreo["temperature"] = temperatura
        hacer_muestreo = muestreo.get("temperature", 0) > 0
        if not hacer_muestreo:
            muestreo = {}
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        inicio = time.time()
        with torch.inference_mode():
            salida = self.modelo.generate(
                **entradas,
                max_new_tokens=max_tokens,
                do_sample=hacer_muestreo,
                repetition_penalty=self.repetition_penalty,
                pad_token_id=self.tokenizer.pad_token_id or self.tokenizer.eos_token_id,
                **muestreo,
            )
        segundos = time.time() - inicio
        nuevos = salida[0][entradas["input_ids"].shape[1] :]
        respuesta = limpiar_salida(self.tokenizer.decode(nuevos, skip_special_tokens=True))
        self.ultima = {
            "tokens_entrada": int(entradas["input_ids"].shape[1]),
            "tokens_salida": int(len(nuevos)),
            "segundos": round(segundos, 2),
            "tokens_por_s": round(len(nuevos) / segundos, 1) if segundos > 0 else None,
            "vram_pico_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2) if torch.cuda.is_available() else None,
            "degenerada": es_degenerada(respuesta),
        }
        return respuesta
