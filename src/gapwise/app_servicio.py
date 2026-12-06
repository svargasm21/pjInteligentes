"""Lógica pura de la app web final: análisis, práctica y calificación.

Este módulo contiene funciones sin efectos secundarios (sin Gradio, sin archivos),
para que sean totalmente testeables con modelos falsos en CPU.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Optional, Sequence, Any

from gapwise import NIVELES
from gapwise.contratos import (
    HUECO,
    Ejercicio,
    EjercicioLLM,
    Evidencia,
    MetadatosPractica,
    PerfilDebilidades,
    Practica,
    Resultado,
)
from gapwise.debilidades.evidencias import Edit, aplicar_edits
from gapwise.ejercicios.calificar import calificar as calificar_respuesta
from gapwise.ejercicios.generador import Generador, texto_para_nivel
from gapwise.ejercicios.llm import LLMFalso, LLM
from gapwise.nivel.clasificar import clasificar_multilingue
from gapwise.voz.transcribir import analizar_audio, TranscriptorWhisper


@dataclass
class SesionEstado:
    """Estado serializable de una sesión de usuario."""
    perfil: Optional[PerfilDebilidades] = None
    practica: Optional[Practica] = None
    indice_ejercicio: int = 0
    respuestas: dict = field(default_factory=dict)  # {indice: respuesta_usuario}
    aciertos: int = 0
    fallos: int = 0
    inicio_tiempo: float = field(default_factory=time.time)


def analizar(
    texto: str | None = None,
    audio=None,
    idioma: str | None = "auto",
    modo_mixto: bool = False,
    estimador=None,
    transcriptor: TranscriptorWhisper | None = None,
    llm: LLM | None = None,
    generador: Generador | None = None,
) -> dict:
    """Analiza la entrada y devuelve un diccionario con nivel, perfil, fluidez y avisos.

    Returns
    -------
    dict
        {
            "transcripcion": str,
            "idioma": str,
            "palabras": list,
            "fluidez": dict,
            "nivel": str,
            "perfil": PerfilDebilidades | None,
            "avisos": list[str],
        }
    """
    from gapwise.demo import procesar as demo_procesar

    # 1. Procesar entrada (texto o audio) usando la lógica de demo.py
    resultado_demo = demo_procesar(
        estimador=estimador,
        transcriptor=transcriptor,
        texto=texto,
        audio=audio,
        idioma=idioma,
        modo_mixto=modo_mixto,
        borrar_audio=True,
    )

    # Extraer datos del resultado de demo
    transcripcion = resultado_demo.get("transcripcion", "")
    idioma_detectado = resultado_demo.get("idioma", "")
    fluidez = resultado_demo.get("fluidez", {})
    palabras = resultado_demo.get("palabras", [])
    avisos = list(resultado_demo.get("avisos", []))

    # 2. Estimar nivel y construir perfil de debilidades
    perfil: Optional[PerfilDebilidades] = None
    nivel_estimado = ""

    if estimador is not None and transcripcion.strip():
        try:
            info_nivel = clasificar_multilingue(estimador, transcripcion, idioma=idioma_detectado)
            nivel_estimado = info_nivel["nivel"]
            # Intentar obtener perfil de debilidades usando el diagnóstico interno
            # (si hay LLM disponible)
            if llm is not None:
                try:
                    from gapwise.debilidades.diagnostico import diagnosticar_texto

                    diag = diagnosticar_texto(
                        transcripcion,
                        estimador,
                        llm,
                        idioma=idioma_detectado,
                        max_debilidades=3,
                        min_errores=1,
                    )
                    if diag and diag.debilidades:
                        perfil = diag
                except Exception:
                    # Si falla el diagnóstico, continuamos sin perfil
                    pass
        except ValueError:
            pass

    if not perfil and niveletas_estimado:
        perfil = PerfilDebilidades(
            id="auto",
            nivel_estimado=nivel_estimado,
            nivel_objetivo=_siguiente_nivel(nivel_estimado),
            debilidades=[],
            tema=None,
            fuente="auto",
            num_palabras=len(transcripcion.split()),
        )

    # 3. Si hay perfil y generador, crear práctica
    practica: Optional[Practica] = None
    if perfil is not None and generador is not None:
        try:
            modo = "personalizado" if perfil.debilidades else "generico"
            practica = generador.generar(perfil, modo=modo)
        except Exception:
            pass

    return {
        "transcripcion": transcripcion,
        "idioma": idioma_detectado,
        "palabras": palabras,
        "fluidez": fluidez,
        "nivel": nivel_estimado,
        "perfil": perfil,
        "practica": practica,
        "avisos": avisos,
    }


def _siguiente_nivel(nivel: str) -> str:
    """Devuelve el siguiente nivel en la escala MCER."""
    try:
        i = NIVELES.index(nivel)
        return NIVELES[min(i + 1, len(NIVELES) - 1)]
    except ValueError:
        return "C2"


def crear_practica(
    perfil: PerfilDebilidades,
    generador: Generador,
    modo: str = "personalizado",
) -> Practica:
    """Genera una práctica a partir de un perfil de debilidades."""
    return generador.generar(perfil, modo=modo)


def calificar_respuesta(
    practica: Practica,
    indice: int,
    respuesta_usuario: str,
) -> Resultado:
    """Califica la respuesta del usuario para un ejercicio dado."""
    ejercicio = practica.ejercicios[indice]
    return calificar_respuesta(ejercicio, respuesta_usuario)


def resumen_sesion(estado: SesionEstado) -> dict:
    """Devuelve un resumen de la sesión actual."""
    tiempo_total = round(time.time() - estado.inicio_tiempo, 2)
    return {
        "total_ejercicios": len(estado.practica.ejercicios) if estado.practica else 0,
        "aciertos": estado.aciertos,
        "fallos": estado.fallos,
        "porcentaje_aciertos": round(100 * estado.aciertos / max(1, len(estado.practica.ejercicios)), 2) if estado.practica else 0,
        "tiempo_total_s": tiempo_total,
    }