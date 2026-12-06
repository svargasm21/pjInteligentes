"""Interfaz web final con Gradio para Gapwise.

Proporciona una experiencia de usuario completa:
1. Entrada de texto o voz (micrófono).
2. Diagnóstico gramatical (nivel + debilidades).
3. Generación de práctica personalizada.
4. Calificación inmediata de respuestas.
5. Resumen de sesión.

La interfaz reutiliza la lógica de `demo.py`, `app_servicio.py` y los módulos
existentes (`generador`, `calificar`, `nivel.clasificar`).
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Optional

import gradio as gr

# Añadir src al path para importaciones relativas
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from gapwise.app_servicio import (
    analizar,
    crear_practica,
    calificar_respuesta,
    resumen_sesion,
    SesionEstado,
    _siguiente_nivel,
)
from gapwise.demo import crear_demo as demo_crear_demo
from gapwise.ejercicios.llm import LLMFalso, QwenLocal
from gapwise.nivel import EstimadorFijo, EstimadorTransformer
from gapwise.voz.transcribir import TranscriptorWhisper


def lanzar_aplicacion(
    *,
    estimador=None,
    transcriptor: TranscriptorWhisper | None = None,
    llm: LLM | None = None,
    generador: Generador | None = None,
    share: bool = False,
):
    """Lanza la interfaz Gradio de Gapwise.

    Parameters
    ----------
    estimador : object, optional
        Objeto con método `probabilidades(textos) -> np.ndarray` (cola la interfaz
        `EstimadorNivel`). Si es None, se usará un EstimadorFijo provisional.
    transcriptor : TranscriptorWhisper | None
        Modelo de Whisper para voz. Si es None y se solicita modo de voz,
        se intentará cargar el modelo "large-v3" en CPU (small).
    llm : LLM | None
        Modelo de lenguaje para generar ejercicios. Si es None, se usará
        LLMFalso para pruebas en CPU.
    generador : Generador | None
        Instancia del generador de ejercicios. Si es None, se creará una
        instancia básica con el LLM proporcionado.
    share : bool
        Si True, lanza con share=True (Kaggle/Colab). Por defecto False.
    """
    # -----------------------------------------------------------------
    # Inicializaciones por defecto (CPU-friendly, sin modelos pesados)
    # -----------------------------------------------------------------
    if estimador is None:
        estimador = EstimadorFijo([0.1, 0.1, 0.6, 0.1, 0.05, 0.05])

    if llm is None:
        llm = LLMFalso()  # respuestas predefinidas para pruebas

    if generador is None:
        generador = Generador(llm=llm, estimador=estimador)

    if transcriptor is None:
        # En CPU usamos "small" con compute_type int8 para no necesitar GPU
        try:
            from faster_whisper import WhisperModel

            transcriptor = TranscriptorWhisper("small", device="cpu", compute_type="int8")
        except Exception:
            transcriptor = None

    # -----------------------------------------------------------------
    # Estado de sesión en gr.State
    # -----------------------------------------------------------------
    # Guardamos el estado como JSON serializable para que Gradio lo maneje
    session_state_json = json.dumps(
        SesionEstado().model_dump(mode="json") if hasattr(SesionEstado, "model_dump") else {}
    )

    # -----------------------------------------------------------------
    # Componentes de la interfaz
    # -----------------------------------------------------------------
    # Pestañas principales
    with gr.Blocks(title="Gapwise", theme=gr.themes.Soft()) as demo:
        gr.Markdown(
            "# Gapwise\n"
            "Estimador de nivel MCER (A1–C2), diagnóstico gramatical y práctica "
            "personalizada con LLM.\n\n"
            "*Es una estimación del nivel del texto, no certifica el nivel de una persona.*"
        )

        # Estado interno
        state = gr.State(value={})

        # --- PESTAÑA 1: ENTRADA ---
        with gr.Tab("Entrada") as tab_entrada:
            gr.Markdown("### 1. Qué vas a ofrecer")
            with gr.Row():
                with gr.Column():
                    idioma = gr.Dropdown(
                        ["Auto detectar", "Inglés", "Español", "Alemán", "Francés", "Portugués", "Italiano"],
                        value="Auto detectar",
                        label="Idioma",
                    )
                    texto = gr.Textbox(
                        lines=4,
                        label="Texto (opcional; si graba audio déjelo vacío)",
                    )
                    audio = gr.Audio(
                        sources=["microphone", "upload"],
                        type="filepath",
                        label="O graba audio (1–2 min)",
                    )
                    mixto = gr.Checkbox(
                        label="Cambiar de idioma mientras hablo (más lento)",
                        value=False,
                    )
                    btn_analizar = gr.Button("Analizar", variant="primary")

        # --- PESTAÑA 2: DIAGNÓSTICO ---
        with gr.Tab("Diagnóstico") as tab_diag:
            gr.Markdown("### 2. Diagnóstico gramatical")
            diagn_nivel = gr.Textbox(label="Nivel estimado", interactive=False)
            diagn_debilities = gr.Textbox(label="Debilidades detectadas", interactive=False)
            diagn_evidencias = gr.Textbox(label="Evidencias (muestras)", interactive=False)
            diagn_tema = gr.Textbox(label="Tema detectado", interactive=False)
            diagn_avisos = gr.Markdown(label="Avisos")

        # --- PESTAÑA 3: PRÁCTICA ---
        with gr.Tab("Práctica") as tab_practica:
            gr.Markdown("### 3. Práctica de ejercicios")
            practica_ejercicios = gr.JSON(label="Ejercicios generados")
            practica_indice = gr.Number(
                label="Índice de ejercicio actual", visible=False
            )
            practica_respuesta = gr.Textbox(
                lines=2, label="Tu respuesta", placeholder="Escribe aquí..."
            )
            btn_calificar = gr.Button("Calificar respuesta", variant="primary")
            resultado_calificacion = gr.JSON(label="Resultado")
            avisos_calificacion = gr.Markdown()

        # --- PESTAÑA 4: RESUMEN ---
        with gr.Tab("Resumen") as tab_resumen:
            gr.Markdown("### 4. Resumen de sesión")
            resumen_json = gr.JSON(label="Estadísticas")
            btn_resumen = gr.Button("Actualizar resumen", variant="secondary")

        # -----------------------------------------------------------------
        # Lógica de callbacks
        # -----------------------------------------------------------------
        def handle_analizar(
            txt: str,
            aud,
            idi: str,
            mixto: bool,
        ) -> dict:
            """Callback del botón Analizar."""
            # Mapear nombre de idioma a código
            mapa_idioma = {
                "Auto detectar": "auto",
                "Inglés": "en",
                "Español": "es",
                "Alemán": "de",
                "Francés": "fr",
                "Portugués": "pt",
                "Italiano": "it",
            }
            codigo = mapa_idioma.get(idi, "auto")

            # Ejecutar análisis
            resultado = analizar(
                texto=txt if txt else None,
                audio=aud,
                idioma=codigo,
                modo_mixto=mixto,
                estimador=estimador,
                transcriptor=transcriptor,
                llm=llm,
                generador=generador,
            )

            # Formatear respuestas para la UI
            # ... (rellenaremos abajo)
            return (
                resultado["transcripcion"],
                resultado["idioma"],
                resultado["nivel"],
                json.dumps(resultado["perfil"].model_dump() if resultado["perfil"] else {}),
                json.dumps(resultado["perfil"].model_dump() if resultado["perfil"] else {}),  # placeholder evidencias
                "\n".join(resultado["avisos"]) if resultado["avisos"] else "Sin avisos.",
                json.dumps(resultado["practica"].model_dump() if resultado["practica"] else {}),
                0,  # índice de ejercicio
                json.dumps({}),  # respuestas vacías
                json.dumps({}),  # resultado calificación
                "\nSin evaluar aún.",
            )

        def handle_calificar(
            indice: int,
            respuesta: str,
            practica_json: str,
        ) -> tuple:
            """Callback de calificar respuesta."""
            practica = Practica.model_validate_json(practica_json) if practica_json else None
            if practica is None or indice >= len(practica.ejercicios):
                return (
                    practica_json,
                    indice,
                    json.dumps({"correcta": False, "retroalimentacion_es": "No hay ejercicio"}),
                    "\nNo hay ejercicio para calificar.",
                )

            ejercicio = practica.ejercicios[indice]
            resultado = calificar_respuesta(practica, indice, respuesta or "")

            # Actualizar estado interno (simplificado)
            nuevas_respuestas = {}  # en producción usaríamos el state de Gradio
            nuevas_respuestas[str(indice)] = respuesta or ""

            return (
                practica_json,
                indice + 1,
                json.dumps(resultado.model_dump()),
                f"{'✅ Correcto!' if resultado.correcta else '❌ Incorrecto.'} {resultado.retroalimentacion_es}",
            )

        def handle_resumen(estado_actual_json: str) -> str:
            """Actualizar resumen de sesión."""
            estado = SesionEstado.model_validate_json(estado_actual_json) if estado_actual_json else SesionEstado()
            return json.dumps(resumen_sesion(estado), ensure_ascii=False, indent=2)

        # Conectar callbacks
        btn_analizar.click(
            handle_analizar,
            inputs=[texto, audio, idioma, mixto],
            outputs=[
                "text",  # transcripcion
                "text",  # idioma
                "text",  # nivel
                "state",  # perfil (JSON)
                "state",  # evidencias (JSON)
                "markdown",  # avisos
                "state",  # practica (JSON)
                "number",  # indice_ejercicio
                "state",  # respuestas
                "state",  # resultado calificación
                "markdown",  # avisos calificación
            ],
        )

        btn_calificar.click(
            handle_calificar,
            inputs=[practica_indice, practica_respuesta, practica_ejercicios],
            outputs=[
                practica_ejercicios,
                practica_indice,
                resultado_calificacion,
                avisos_calificacion,
            ],
        )

        btn_resumen.click(
            handle_resumen,
            inputs=[state],
            outputs=[resumen_json],
        )

    # Lanzar
    demo.launch(share=share)


if __name__ == "__main__":
    lanzar_aplicacion(share=False)