"""Configuración del motor: solo variables de entorno (docs/web/motor.md).

| Variable | Por defecto | Uso |
|---|---|---|
| `GAPWISE_ENTORNO` | `produccion` | `desarrollo` permite `GAPWISE_LLM=ejemplos` |
| `GAPWISE_MOTOR_SECRETO` | (obligatoria) | cabecera `X-Gapwise-Secreto`, mínimo 32 caracteres |
| `GAPWISE_MODELO_NIVEL` | `modelos/clasificador_multilingue` | carpeta del clasificador principal (XLM-R) |
| `GAPWISE_MODELO_NIVEL_RESPALDO` | `modelos/clasificador_nivel` | RoBERTa (solo inglés); se usa solo si el principal falta |
| `GAPWISE_WHISPER_MODELO` | `large-v3` | modelo de faster-whisper |
| `GAPWISE_WHISPER_DISPOSITIVO` | `auto` | `auto`, `cpu` o `cuda` |
| `GAPWISE_WHISPER_PRECARGAR` | `1` | `0` carga Whisper en el primer uso |
| `GAPWISE_LLM` | `qwen` | `qwen` (GPU), `ejemplos` (solo desarrollo) o `ninguno` |
| `GAPWISE_LLM_MODELO` | `Qwen/Qwen3-8B` | modelo de chat de Hugging Face |
| `GAPWISE_MOTOR_FALSO` | `0` | `1` = estimador, transcriptor y práctica falsos (sin modelos) |
| `GAPWISE_LIMITE_TEXTO_S`, `GAPWISE_LIMITE_VOZ_S`, `GAPWISE_LIMITE_PRACTICA_S` | ver `limites.py` | tiempo máximo de proceso |
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from gapwise.api.comun import limites

LLM_VALIDOS = ("qwen", "ejemplos", "ninguno")


class ConfigMotorError(RuntimeError):
    """La configuración del motor no permite arrancar. El mensaje nunca incluye secretos."""


@dataclass(frozen=True)
class ConfigMotor:
    entorno: str = "produccion"
    modelo_nivel: str = "modelos/clasificador_multilingue"
    modelo_nivel_respaldo: str = "modelos/clasificador_nivel"
    whisper_modelo: str = "large-v3"
    whisper_dispositivo: str = "auto"
    whisper_precargar: bool = True
    llm: str = "qwen"
    llm_modelo: str = "Qwen/Qwen3-8B"
    falso: bool = False

    @property
    def desarrollo(self) -> bool:
        return self.entorno == "desarrollo"

    @classmethod
    def desde_entorno(cls, entorno: dict[str, str] | None = None) -> ConfigMotor:
        env = os.environ if entorno is None else entorno

        def leer(nombre: str, defecto: str) -> str:
            return env.get(nombre, "").strip() or defecto

        modo = leer("GAPWISE_ENTORNO", "produccion")
        if modo not in ("produccion", "desarrollo"):
            raise ConfigMotorError("GAPWISE_ENTORNO debe ser «produccion» o «desarrollo».")
        llm = leer("GAPWISE_LLM", "qwen").lower()
        if llm not in LLM_VALIDOS:
            raise ConfigMotorError(f"GAPWISE_LLM debe ser uno de: {', '.join(LLM_VALIDOS)}.")
        if llm == "ejemplos" and modo != "desarrollo":
            raise ConfigMotorError(
                "GAPWISE_LLM=ejemplos solo se permite con GAPWISE_ENTORNO=desarrollo: "
                "no son ejercicios generados por el LLM."
            )
        dispositivo = leer("GAPWISE_WHISPER_DISPOSITIVO", "auto").lower()
        if dispositivo not in ("auto", "cpu", "cuda"):
            raise ConfigMotorError("GAPWISE_WHISPER_DISPOSITIVO debe ser auto, cpu o cuda.")
        return cls(
            entorno=modo,
            modelo_nivel=leer("GAPWISE_MODELO_NIVEL", cls.modelo_nivel),
            modelo_nivel_respaldo=leer("GAPWISE_MODELO_NIVEL_RESPALDO", cls.modelo_nivel_respaldo),
            whisper_modelo=leer("GAPWISE_WHISPER_MODELO", cls.whisper_modelo),
            whisper_dispositivo=dispositivo,
            whisper_precargar=leer("GAPWISE_WHISPER_PRECARGAR", "1") not in ("0", "false", "no"),
            llm=llm,
            llm_modelo=leer("GAPWISE_LLM_MODELO", cls.llm_modelo),
            falso=leer("GAPWISE_MOTOR_FALSO", "0") in ("1", "true", "si", "sí"),
        )


def validar_secreto(secreto: str | None) -> None:
    """Falla si el secreto falta o es débil (el motor no arranca sin él)."""
    if not secreto:
        raise ConfigMotorError("Falta la variable GAPWISE_MOTOR_SECRETO.")
    if len(secreto) < limites.SECRETO_MIN_CONFIG:
        raise ConfigMotorError(f"GAPWISE_MOTOR_SECRETO debe tener al menos {limites.SECRETO_MIN_CONFIG} caracteres.")
