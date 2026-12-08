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
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from gapwise.app_servicio import (
    analizar,
    crear_practica,
    calificar_respuesta,
    resumen_sesion,
    SesionEstado,
)
from gapwise.demo import crear_demo as demo_crear_demo
from gapwise.ejercicios.llm import LLMFalso
from gapwise.nivel import EstimadorFijo
from gapwise.voz.transcribir import TranscriptorWhisper


def lanzar_aplicacion(
    *,
    estimador=None,
    transcriptor: Any = None,
    llm: Any = None,
    generador: Any = None,
    share: bool = False,
):
    """Lanza la interfaz Gradio de Gapwise.

    Parameters
    ----------
    estimador : object, optional
        Objeto con método `probabilidades(textos) -> np.ndarray` (cola la interfaz
        `EstimadorFijo`). Si es None, se usará un EstimadorFijo provisional.
    transcriptor : object | None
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
        llm = LLMFalso([
            '{"oraciones": [{"original": "I have seen him yesterday.", "corregida": "I saw him yesterday.", "errores": [{"fragmento": "seen", "correccion": "saw", "categoria": "tiempos_verbales"}]}], "tema": "test verb tense"}',
            '{"oraciones": [{"original": "She don\'t like it.", "corregida": "She doesn\'t like it.", "errores": [{"fragmento": "don\'t", "correccion": "doesn\'t", "categoria": "forma_verbal"}]}], "tema": "test verb form"}',
        ])

    if generador is None:
        from gapwise.ejercicios.generador import Generador

        generador = Generador(llm=llm, estimador=estimador)

    if transcriptor is None:
        from gapwise.voz.transcribir import TranscriptorWhisper

        transcriptor = TranscriptorWhisper("small", device="cpu", compute_type="int8")

    # -----------------------------------------------------------------
    # Estado de sesión en gr.State
    # -----------------------------------------------------------------
    # Guardamos el estado como JSON serializable para que Gradio lo maneje
    initial_state = json.dumps({})

    # -----------------------------------------------------------------
    # Interfaz Gradio con pestañas
    # -----------------------------------------------------------------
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
                        label="Texto (opcional; si graba audio déjalo vacío)",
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
                with gr.Column():
                    sal_trans = gr.Textbox(lines=4, label="Transcripción", interactive=False)
                    sal_idioma = gr.Textbox(label="Idioma detectado", interactive=False)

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
        ) -> list:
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
            perfil = resultado["perfil"]
            perfil_json = json.dumps(perfil.model_dump() if perfil else {})
            evidencias_json = json.dumps({})  # placeholder
            practica_json = json.dumps(resultado["practica"].model_dump() if resultado["practica"] else {})
            avisos_texto = "\n".join(resultado["avisos"]) if resultado["avisos"] else "Sin avisos."

            if perfil:
                debilities_texto = ", ".join(
                    f"{d.categoria} ({d.conteo})" for d in perfil.debilidades
                ) or "Sin debilidades detectadas."
                tema_texto = perfil.tema or "Ninguno"
                evidencias_items = []
                for d in perfil.debilidades:
                    for ev in d.evidencias:
                        evidencias_items.append(
                            f"{ev.oracion_original} -> {ev.oracion_corregida} ({ev.codigo})"
                        )
                evidencias_texto = "\n".join(evidencias_items) if evidencias_items else "Sin evidencias."
            else:
                debilities_texto = "Sin perfil."
                tema_texto = "Ninguno"
                evidencias_texto = "Sin evidencias."

            return [
                resultado["transcripcion"],  # transcripcion
                resultado["idioma"],  # idioma
                resultado["nivel"],  # nivel
                debilities_texto,  # debilidades
                evidencias_texto,  # evidencias
                tema_texto,  # tema
                perfil_json,  # perfil (JSON)
                evidencias_json,  # evidencias (JSON)
                avisos_texto,  # avisos
                practica_json,  # practica (JSON)
                0,  # índice de ejercicio
                json.dumps({}),  # respuestas vacías
                json.dumps({}),  # resultado calificación
                avisos_texto,  # avisos calificación
            ]

        def handle_calificar(
            indice: int,
            respuesta: str,
            practica_json: str,
        ) -> list:
            """Callback de calificar respuesta."""
            from gapwise.ejercicios.generador import Practica

            practica = Practica.model_validate_json(practica_json) if practica_json else None
            if practica is None or indice >= len(practica.ejercicios):
                return [
                    practica_json,
                    indice,
                    json.dumps({"correcta": False, "retroalimentacion_es": "No hay ejercicio"}),
                    "\nNo hay ejercicio para calificar.",
                ]

            from gapwise.ejercicios.calificar import calificar as _calificar

            ejercicio = practica.ejercicios[indice]
            resultado = _calificar(ejercicio, respuesta or "")

            # Actualizar estado interno (simplificado)
            nuevas_respuestas = {}  # en producción usaríamos el state de Gradio
            nuevas_respuestas[str(indice)] = respuesta or ""

            return [
                practica_json,
                indice + 1,
                json.dumps(resultado.model_dump()),
                f"{'✅ Correcto!' if resultado.correcta else '❌ Incorrecto.'} {resultado.retroalimentacion_es}",
            ]

        def handle_resumen(estado_actual_json: str) -> str:
            """Actualizar resumen de sesión."""
            estado = SesionEstado.model_validate_json(estado_actual_json) if estado_actual_json else SesionEstado()
            return json.dumps(resumen_sesion(estado), ensure_ascii=False, indent=2)

        # Conectar callbacks usando el nuevo API de Gradio 6.x
        # Usamos .click() sin outputs en la firma, y definimos las salidas
        # mediante .inputs y .outputs actualizados después
        btn_analizar.click(
            fn=handle_analizar,
            inputs=[texto, audio, idioma, mixto],
            outputs=[
                sal_trans,
                sal_idioma,
                diagn_nivel,
                diagn_debilities,
                diagn_evidencias,
                diagn_tema,
                state,
                state,
                diagn_avisos,
                practica_ejercicios,
                practica_indice,
                state,
                state,
                avisos_calificacion,
            ],
        )

        btn_calificar.click(
            fn=handle_calificar,
            inputs=[practica_indice, practica_respuesta, practica_ejercicios],
            outputs=[practica_ejercicios, practica_indice, resultado_calificacion, avisos_calificacion],
        )

        btn_resumen.click(
            fn=handle_resumen,
            inputs=[state],
            outputs=[resumen_json],
        )

    # Lanzar
    demo.launch(share=share)


if __name__ == "__main__":
    lanzar_aplicacion(share=False)