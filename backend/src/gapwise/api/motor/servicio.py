"""Lógica del motor: envuelve las funciones existentes sin duplicarlas.

- texto: `clasificar_multilingue` -> `ResultadoNivel` (copia las reglas de `demo.procesar`: un idioma que el
  modelo no vio da `nivel=None` y un aviso en español, nunca un nivel inventado ni un error HTTP).
- voz: `servicios.decodificar` (memoria) -> `analizar_audio(..., borrar_audio=True)` -> nivel del texto.
- práctica: `Generador(llm_envuelto, estimador=...)`, o `ejemplos.practica_de_ejemplos` en desarrollo.
- calificación: `calificar`.

Los logs no llevan texto, transcripciones ni bytes.
"""

from __future__ import annotations

import re

from gapwise.dominio.contratos import Palabra, PerfilDebilidades, Practica, Resultado
from gapwise.dominio.idiomas import IDIOMAS
from gapwise.api.esquemas import ResultadoNivel, ResultadoVoz, SolicitudCalificar, SolicitudNivel
from gapwise.api.motor.cola import ErrorTrabajo, Trabajo
from gapwise.api.motor.modelos import Servicios

_PALABRAS = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")


def _sin_repetidos(avisos: list[str]) -> list[str]:
    return list(dict.fromkeys(avisos))


def _codigo_o_none(codigo: str | None) -> str | None:
    return codigo if codigo in IDIOMAS else None


# ------------------------------------------------------------------- texto


def estimar_nivel(servicios: Servicios, texto: str, idioma: str = "auto") -> ResultadoNivel:
    """Nivel de un texto. Idioma no soportado por el modelo -> `nivel=None` + aviso (RF-09)."""
    from gapwise.servicios.nivel.clasificar import clasificar_multilingue

    elegido = None if idioma == "auto" else idioma
    with servicios.cerrojo_clasificador:
        try:
            r = clasificar_multilingue(servicios.clasificador, texto, idioma=elegido)
        except ValueError as e:
            return _sin_nivel(servicios, texto, elegido, str(e))
    return ResultadoNivel(
        nivel=r["nivel"],
        vecinos=r["vecinos"],
        probabilidades=r["probabilidades"],
        nivel_esperado=r["nivel_esperado"],
        palabras=r["palabras"],
        idioma=_codigo_o_none(r["idioma"]),
        idioma_detectado=_codigo_o_none(r["idioma_detectado"]),
        confianza_idioma=r["confianza_idioma"],
        estimador=servicios.etiqueta_clasificador,
        avisos=_sin_repetidos(r["avisos"]),
    )


def _sin_nivel(servicios: Servicios, texto: str, elegido: str | None, aviso: str) -> ResultadoNivel:
    from gapwise.dominio.idiomas import detectar_idioma
    from gapwise.servicios.nivel.multi_datos import normalizar_texto

    detectado, confianza = detectar_idioma(normalizar_texto(texto))
    return ResultadoNivel(
        nivel=None,
        palabras=len(_PALABRAS.findall(texto)),
        idioma=_codigo_o_none(elegido or detectado),
        idioma_detectado=_codigo_o_none(detectado),
        confianza_idioma=round(confianza, 3) if detectado else None,
        estimador=servicios.etiqueta_clasificador,
        avisos=[aviso],
    )


def analizar_texto(servicios: Servicios, solicitud: SolicitudNivel) -> ResultadoNivel:
    return estimar_nivel(servicios, solicitud.texto, solicitud.idioma)


# --------------------------------------------------------------- calificación


def calificar_respuesta(solicitud: SolicitudCalificar) -> Resultado:
    from gapwise.servicios.ejercicios.calificar import calificar

    return calificar(solicitud.ejercicio, solicitud.respuesta)


# --------------------------------------------------------------------- voz


def analizar_voz(servicios: Servicios, trabajo: Trabajo, idioma: str, modo_mixto: bool) -> ResultadoVoz:
    """Corre en el hilo de la cola. Los bytes del audio se sueltan en cuanto se decodifican (RF-04)."""
    from gapwise.servicios.voz.fluidez import es_muletilla
    from gapwise.servicios.voz.transcribir import analizar_audio

    trabajo.progreso = "Leyendo el audio"
    try:
        arreglo = servicios.decodificar(trabajo.entrada)
    finally:
        trabajo.entrada = None
    try:
        trabajo.comprobar_plazo()
        trabajo.progreso = "Transcribiendo"
        r = analizar_audio(
            servicios.transcriptor,
            arreglo,
            idioma=idioma,
            estimador=None,  # el nivel se estima aquí: un idioma no soportado no debe tumbar el trabajo
            borrar_audio=True,
            modo_mixto=modo_mixto,
        )
    finally:
        del arreglo
    trabajo.comprobar_plazo()
    t = r["transcripcion"]
    avisos = list(r["avisos"])
    nivel = None
    if t.texto.strip():
        if servicios.hay_clasificador:
            trabajo.progreso = "Estimando el nivel"
            nivel = estimar_nivel(servicios, t.texto, t.idioma)
            avisos += nivel.avisos
        else:
            avisos.append("No hay clasificador de nivel cargado.")
    palabras = [p.model_copy(update={"es_muletilla": es_muletilla(p, t.idioma)}) for p in t.palabras]
    t = t.model_copy(update={"palabras": palabras})
    return ResultadoVoz(
        transcripcion=t,
        fluidez=r["fluidez"],
        idiomas_por_tiempo=r["idiomas_por_tiempo"],
        nivel=nivel,
        avisos=_sin_repetidos(avisos),
    )


# ---------------------------------------------------------------- práctica


class LLMConProgreso:
    """Adaptador de la interfaz `LLM`: informa del progreso y corta antes de cada llamada si se pasó el plazo."""

    def __init__(self, llm, trabajo: Trabajo) -> None:
        self._llm = llm
        self._trabajo = trabajo
        self.llamadas = 0
        self.nombre = getattr(llm, "nombre", "desconocido")

    def generar(self, mensajes, max_tokens: int = 1024, temperatura: float | None = None) -> str:
        self._trabajo.comprobar_plazo()
        self.llamadas += 1
        self._trabajo.progreso = f"Generando ejercicios (llamada {self.llamadas})"
        return self._llm.generar(mensajes, max_tokens=max_tokens, temperatura=temperatura)


def generar_practica(servicios: Servicios, trabajo: Trabajo, perfil: PerfilDebilidades, modo: str) -> Practica:
    """Corre en el hilo de la cola."""
    if servicios.practica_ejemplos:
        from gapwise.api.motor.ejemplos import practica_de_ejemplos

        trabajo.progreso = "Preparando ejercicios de ejemplo"
        practica = practica_de_ejemplos(perfil, modo)
    else:
        from gapwise.servicios.ejercicios.generador import Generador

        # El clasificador verifica el nivel del texto de los ejercicios, que está en inglés: si no
        # incluye el inglés, no se verifica (y se avisa) en lugar de medir con un modelo que no lo vio.
        verifica = servicios.hay_clasificador and "en" in servicios.idiomas_clasificador
        generador = Generador(
            LLMConProgreso(servicios.llm, trabajo),
            estimador=servicios.clasificador if verifica else None,
            # El nivel de los ejercicios se mide, pero no se regenera por él: el clasificador no es fiable con
            # frases sueltas (las juzga A1) y repetir toda la práctica agota el plazo.
            **{"revisar": True, "max_rondas_nivel": 0, **servicios.opciones_generador},
        )
        practica = generador.generar(perfil, modo)
        # El nivel queda en `metadatos.nivel_ejercicios`; como aviso al usuario solo confundiría.
        practica.metadatos.errores = [e for e in practica.metadatos.errores if not e.startswith("nivel fuera de rango")]
        if not verifica:
            practica.metadatos.errores.append("No se verificó el nivel de los ejercicios: el clasificador no incluye inglés.")
    if not practica.ejercicios:
        raise ErrorTrabajo("error_generacion")
    return practica
