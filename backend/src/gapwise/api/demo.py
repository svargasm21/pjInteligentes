"""Demo web de Gapwise con Gradio: escribir o hablar en un idioma y ver nivel, idioma y fluidez.

La lógica está en `procesar` (se prueba sin Gradio ni GPU); `crear_demo` solo arma la interfaz.
El audio grabado se borra después de transcribirlo, como dice la propuesta.
"""

from __future__ import annotations

from gapwise.dominio.idiomas import NOMBRES, OPCIONES_SELECTOR

COLUMNAS_PALABRAS = ["palabra", "inicio (s)", "fin (s)", "idioma", "muletilla"]


def procesar(estimador, transcriptor, texto: str | None = None, audio=None, idioma: str = "auto",
             modo_mixto: bool = False, borrar_audio: bool = True) -> dict:
    """Devuelve un dict listo para mostrar. Si hay audio se usa el audio; si no, el texto."""
    from gapwise.servicios.nivel.clasificar import clasificar_multilingue, formatear
    from gapwise.servicios.voz.fluidez import es_muletilla

    salida = {"transcripcion": "", "idioma": "", "palabras": [], "fluidez": {}, "nivel": "", "avisos": []}
    codigo = OPCIONES_SELECTOR.get(idioma, idioma)

    if audio is not None:
        if transcriptor is None:
            salida["avisos"].append("No hay modelo de voz cargado.")
            return salida
        from gapwise.servicios.voz.transcribir import analizar_audio

        r = analizar_audio(transcriptor, audio, idioma=codigo, estimador=None, borrar_audio=borrar_audio,
                           modo_mixto=modo_mixto)
        t = r["transcripcion"]
        salida["transcripcion"] = t.texto
        salida["idioma"] = _describir_idioma(t.idioma, t.probabilidades_idioma, r["idiomas_por_tiempo"])
        salida["palabras"] = [
            [p.texto, round(p.inicio, 2), round(p.fin, 2), p.idioma or t.idioma, "sí" if es_muletilla(p, t.idioma) else ""]
            for p in t.palabras
        ]
        f = r["fluidez"]
        salida["fluidez"] = {
            "Tiempo de habla (s)": f.tiempo_habla_s,
            "Palabras": f.palabras,
            "Palabras por minuto": f.palabras_por_minuto,
            "Pausas de más de 0,5 s": f.pausas_largas,
            "Pausas largas por minuto": f.pausas_largas_por_minuto,
            "Duración media de esas pausas (s)": f.pausa_media_s,
            "Muletillas": f.muletillas,
        }
        salida["avisos"] += r["avisos"]
        texto, codigo = t.texto, t.idioma

    if not texto or not texto.strip():
        if audio is None:
            salida["avisos"].append("Escribe un texto o graba un audio.")
        return salida
    if estimador is None:
        salida["avisos"].append("No hay clasificador de nivel cargado.")
        return salida
    try:
        nivel = clasificar_multilingue(estimador, texto, idioma=codigo)
    except ValueError as e:
        salida["avisos"].append(str(e))
        return salida
    salida["nivel"] = formatear(nivel)
    salida["avisos"] += nivel["avisos"]
    if not salida["idioma"]:
        salida["idioma"] = NOMBRES.get(nivel["idioma"], "desconocido") if nivel["idioma"] else "desconocido"
    salida["avisos"] = list(dict.fromkeys(salida["avisos"]))  # sin repetidos, en orden
    return salida


def _describir_idioma(idioma: str, probs: dict[str, float], por_tiempo: dict[str, float]) -> str:
    partes = [f"{NOMBRES.get(idioma, idioma)}"]
    if probs:
        partes.append("probabilidades: " + ", ".join(f"{NOMBRES.get(k, k)} {100 * v:.0f} %" for k, v in list(probs.items())[:3]))
    if len(por_tiempo) > 1:
        partes.append("habla por idioma: " + ", ".join(f"{NOMBRES.get(k, k)} {v:.1f} s" for k, v in por_tiempo.items()))
    return " | ".join(partes)


def crear_demo(estimador, transcriptor):
    """Interfaz Gradio. En Kaggle o Colab: `crear_demo(...).launch(share=True)`."""
    import gradio as gr

    def _ejecutar(texto, audio, idioma, mixto):
        r = procesar(estimador, transcriptor, texto=texto, audio=audio, idioma=idioma, modo_mixto=mixto)
        avisos = "\n".join(f"- {a}" for a in r["avisos"]) or "Sin avisos."
        return r["transcripcion"], r["idioma"], r["nivel"], r["fluidez"], r["palabras"], avisos

    with gr.Blocks(title="Gapwise") as demo:
        gr.Markdown(
            "# Gapwise\nEscribe o habla en inglés, español, alemán, francés, portugués o italiano. "
            "El sistema estima el nivel del texto (A1–C2) y, si hablas, mide tus pausas y tu velocidad.\n\n"
            "*Es una estimación del nivel del texto, no certifica el nivel de una persona. El audio se borra "
            "después de transcribirlo.*"
        )
        with gr.Row():
            with gr.Column():
                idioma = gr.Dropdown(list(OPCIONES_SELECTOR), value="Detectar automáticamente", label="Idioma")
                texto = gr.Textbox(lines=6, label="Texto (si no grabas audio)")
                audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="O habla (1–2 minutos)")
                mixto = gr.Checkbox(label="Cambio de idioma mientras hablo (más lento)")
                boton = gr.Button("Analizar", variant="primary")
            with gr.Column():
                sal_idioma = gr.Textbox(label="Idioma detectado")
                sal_trans = gr.Textbox(label="Transcripción", lines=4)
                sal_nivel = gr.Textbox(label="Nivel estimado", lines=12)
                sal_fluidez = gr.JSON(label="Fluidez")
                sal_avisos = gr.Markdown()
        sal_palabras = gr.Dataframe(headers=COLUMNAS_PALABRAS, label="Palabras con sus tiempos")
        boton.click(_ejecutar, [texto, audio, idioma, mixto],
                    [sal_trans, sal_idioma, sal_nivel, sal_fluidez, sal_palabras, sal_avisos])
    return demo
