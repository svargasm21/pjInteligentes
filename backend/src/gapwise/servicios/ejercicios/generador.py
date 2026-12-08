"""Generador de practica: PerfilDebilidades -> Practica.

Por cada debilidad:
1. Pide al LLM una tanda de ejercicios (completar y corregir) en JSON.
2. Valida el JSON con pydantic; si falla, reintenta pasando el error al modelo.
3. Verifica cada ejercicio (reglas + ERRANT) y regenera solo los que fallan. Con `revisar=True`, además
   el LLM juzga a ciegas las oraciones (ver `revisar.py`).
4. Agrega un ejercicio "corregir" con una frase real del usuario (clave humana).
Al final verifica el nivel de toda la practica con el estimador y, si queda lejos,
regenera con una indicacion de "demasiado dificil/facil".
"""

from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field
from typing import Callable

from pydantic import ValidationError

from gapwise.dominio.contratos import (
    HUECO,
    Ejercicio,
    EjercicioLLM,
    Evidencia,
    MetadatosPractica,
    PerfilDebilidades,
    Practica,
    TandaLLM,
)
from gapwise.dominio.categorias import CATEGORIAS_GENERICAS, DESCRIPCION_ES, ETIQUETA_ES
from gapwise.infraestructura.llm import LLM
from gapwise.servicios.ejercicios.prompts import construir_mensajes
from gapwise.servicios.ejercicios.revisar import revisar_lote
from gapwise.servicios.ejercicios.verificar import Fallo, normalizar_huecos, verificar_lote

_BLOQUE = re.compile(r"```(?:json)?\s*(\{.*\})\s*```", re.DOTALL)
_PARENTESIS = re.compile(r"\s*\([^)]*\)")


class ErrorGeneracion(Exception):
    """El LLM no produjo un JSON valido tras agotar los intentos."""


# ---------------------------------------------------------------------- JSON


def extraer_json(texto: str) -> str:
    m = _BLOQUE.search(texto)
    if m:
        return m.group(1)
    ini, fin = texto.find("{"), texto.rfind("}")
    if ini == -1 or fin <= ini:
        raise ValueError("no JSON object found in the answer")
    return texto[ini : fin + 1]


def parsear_tanda(texto: str) -> TandaLLM:
    datos = json.loads(extraer_json(texto))
    if isinstance(datos, list):
        datos = {"ejercicios": datos}
    for ej in datos.get("ejercicios", []) if isinstance(datos, dict) else []:
        if isinstance(ej, dict):
            if isinstance(ej.get("enunciado"), str):
                ej["enunciado"] = normalizar_huecos(ej["enunciado"])
            if isinstance(ej.get("respuestas_validas"), str):
                ej["respuestas_validas"] = [ej["respuestas_validas"]]
            if isinstance(ej.get("tipo"), str):
                ej["tipo"] = ej["tipo"].strip().lower()
    return TandaLLM.model_validate(datos)


def generar_tanda(
    llm: LLM, mensajes: list[dict], max_intentos: int = 3, max_tokens: int = 1400
) -> tuple[list[EjercicioLLM], int]:
    """Devuelve (ejercicios, llamadas_usadas). Lanza ErrorGeneracion si se agotan los intentos."""
    conversacion = list(mensajes)
    ultimo_error = ""
    for intento in range(1, max_intentos + 1):
        salida = llm.generar(conversacion, max_tokens=max_tokens)
        try:
            return parsear_tanda(salida).ejercicios, intento
        except (ValueError, ValidationError) as e:
            ultimo_error = str(e).splitlines()[0][:300] if str(e) else type(e).__name__
            if isinstance(e, ValidationError):
                ultimo_error = "; ".join(
                    f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()[:5]
                )
            conversacion = list(mensajes) + [
                {"role": "assistant", "content": salida[:3000]},
                {
                    "role": "user",
                    "content": f"Your answer is not valid for the required JSON format ({ultimo_error}). "
                    'Answer again with only the JSON object with the key "ejercicios".',
                },
            ]
    raise ErrorGeneracion(f"JSON inválido tras {max_intentos} intentos: {ultimo_error}")


# -------------------------------------------------------- Ejercicio del usuario


def ejercicio_desde_evidencia(ev: Evidencia, categoria: str, id_: str) -> Ejercicio:
    if ev.fragmento.strip() and ev.correccion.strip():
        detalle = f"Escribiste «{ev.fragmento.strip()}»; lo correcto es «{ev.correccion.strip()}»."
    elif ev.fragmento.strip():
        detalle = f"Sobra «{ev.fragmento.strip()}»."
    else:
        detalle = f"Falta «{ev.correccion.strip()}»."
    return Ejercicio(
        id=id_,
        tipo="corregir",
        debilidad=categoria,
        instruccion_es=f"Esta frase la escribiste tú. Corrige el error de {ETIQUETA_ES[categoria]}.",
        enunciado=ev.oracion_con_error,
        respuestas_validas=[ev.oracion_corregida],
        explicacion_es=f"{detalle} Repasa: {DESCRIPCION_ES[categoria]}.",
        frase_del_usuario=True,
    )


# -------------------------------------------------------------- Nivel (texto)


def texto_para_nivel(ejercicios: list[EjercicioLLM]) -> str:
    """Texto de la practica con huecos llenos y frases corregidas (sin errores)."""
    partes = []
    for ej in ejercicios:
        if ej.tipo == "completar":
            s = _PARENTESIS.sub("", ej.enunciado).replace(HUECO, ej.respuestas_validas[0], 1)
        else:
            s = ej.respuestas_validas[0]
        partes.append(s.strip())
    return " ".join(partes)


# --------------------------------------------------------------- Generador


@dataclass
class _Registro:
    llamadas: int = 0
    descartados: int = 0
    errores: list[str] = field(default_factory=list)
    fallos_por_regla: dict[str, int] = field(default_factory=dict)


class Generador:
    def __init__(
        self,
        llm: LLM,
        *,
        estimador=None,
        guia_egp: Callable[[str, str], str | None] | None = None,
        ejercicios_por_debilidad: int = 4,
        max_intentos_json: int = 3,
        max_rondas: int = 2,
        verificar: bool = True,
        revisar: bool = False,
        tolerancia_nivel: float = 1.0,
        max_rondas_nivel: int = 1,
        max_tokens: int = 1400,
    ):
        self.llm = llm
        self.estimador = estimador
        self.guia_egp = guia_egp
        self.n = ejercicios_por_debilidad
        self.max_intentos_json = max_intentos_json
        self.max_rondas = max_rondas
        self.verificar = verificar
        self.revisar = revisar
        self.tolerancia_nivel = tolerancia_nivel
        self.max_rondas_nivel = max_rondas_nivel
        self.max_tokens = max_tokens
        self.ultimo_registro: _Registro | None = None

    # ------------------------------------------------------------ categoria
    def _generar_categoria(
        self,
        perfil: PerfilDebilidades,
        categoria: str,
        evidencias: list[Evidencia],
        modo: str,
        indicacion_nivel: str | None,
        reg: _Registro,
    ) -> list[EjercicioLLM]:
        objetivo = {"completar": math.ceil(self.n / 2), "corregir": self.n - math.ceil(self.n / 2)}
        aceptados: list[EjercicioLLM] = []
        problemas: list[str] = []
        guia = self.guia_egp(categoria, perfil.nivel_estimado) if self.guia_egp else None
        for _ronda in range(self.max_rondas + 1):
            faltan = {t: max(objetivo[t] - sum(e.tipo == t for e in aceptados), 0) for t in objetivo}
            if len(aceptados) >= self.n or sum(faltan.values()) == 0:
                break
            mensajes = construir_mensajes(
                perfil,
                categoria,
                faltan["completar"],
                faltan["corregir"],
                evidencias=evidencias if modo == "personalizado" else None,
                usar_tema=modo == "personalizado",
                guia_egp=guia,
                indicacion_nivel=indicacion_nivel,
                evitar=[e.enunciado for e in aceptados] or None,
                problemas=problemas[-6:] or None,
            )
            tanda, llamadas = generar_tanda(self.llm, mensajes, self.max_intentos_json, self.max_tokens)
            reg.llamadas += llamadas
            fallos = (
                verificar_lote(tanda, categoria, ya_vistos=[e.enunciado for e in aceptados]) if self.verificar else {}
            )
            if self.verificar and self.revisar:
                self._segunda_revision(tanda, fallos, categoria, reg)
            for i, ej in enumerate(tanda):
                if i in fallos:
                    reg.descartados += 1
                    for f in fallos[i]:
                        reg.fallos_por_regla[f.regla] = reg.fallos_por_regla.get(f.regla, 0) + 1
                        problemas.append(f.para_prompt(ej.enunciado))
                    continue
                if len(aceptados) < self.n:
                    aceptados.append(ej)
        return aceptados

    def _segunda_revision(self, tanda, fallos, categoria, reg) -> None:
        """Añade a `fallos` los ejercicios que el juicio a ciegas del LLM contradice."""
        indices = [i for i in range(len(tanda)) if i not in fallos]
        rechazos, llamadas, completa = revisar_lote(self.llm, [tanda[i] for i in indices])
        reg.llamadas += llamadas
        if not completa:
            reg.errores.append(f"{categoria}: la segunda revisión quedó incompleta")
        for j, motivo in rechazos.items():
            fallos[indices[j]] = [Fallo(indices[j], "revision", motivo)]

    # ------------------------------------------------------------- practica
    def _una_pasada(self, perfil, modo, indicacion_nivel, reg) -> list[tuple[str, list[EjercicioLLM]]]:
        if modo == "generico":
            plan = [(c, []) for c in CATEGORIAS_GENERICAS]
        else:
            plan = [(d.categoria, d.evidencias) for d in perfil.debilidades]
        salida = []
        for categoria, evidencias in plan:
            try:
                ejs = self._generar_categoria(perfil, categoria, evidencias, modo, indicacion_nivel, reg)
            except ErrorGeneracion as e:
                reg.errores.append(f"{categoria}: {e}")
                ejs = []
            salida.append((categoria, ejs))
        return salida

    def generar(self, perfil: PerfilDebilidades, modo: str = "personalizado") -> Practica:
        inicio = time.time()
        reg = _Registro()
        indicacion = None
        mejor = None
        mejor_distancia = math.inf
        valor_nivel = None
        from gapwise import NIVELES

        for ronda in range(self.max_rondas_nivel + 1):
            pasada = self._una_pasada(perfil, modo, indicacion, reg)
            if self.estimador is None:
                mejor = pasada
                break
            todos = [e for _c, ejs in pasada for e in ejs]
            if not todos:
                mejor = mejor or pasada
                break
            from gapwise.servicios.nivel.estimador import verificar_nivel

            ok, valor, indicacion = verificar_nivel(
                self.estimador, texto_para_nivel(todos), perfil.nivel_estimado, self.tolerancia_nivel
            )
            distancia = abs(valor - NIVELES.index(perfil.nivel_estimado))
            if distancia < mejor_distancia:
                mejor, mejor_distancia, valor_nivel = pasada, distancia, valor
            if ok:
                break
            if ronda < self.max_rondas_nivel:
                reg.errores.append(f"nivel fuera de rango ({valor:.2f}); se regenera")
            else:
                reg.errores.append(f"nivel fuera de rango ({valor:.2f}); se usa la versión más cercana")

        ejercicios: list[Ejercicio] = []
        evidencias_por_cat = {d.categoria: d.evidencias for d in perfil.debilidades}
        for categoria, ejs in mejor or []:
            for ej in ejs:
                ejercicios.append(
                    Ejercicio(id=f"e{len(ejercicios) + 1}", debilidad=categoria, **ej.model_dump())
                )
            evs = evidencias_por_cat.get(categoria) or []
            if modo == "personalizado" and evs:
                ejercicios.append(ejercicio_desde_evidencia(evs[0], categoria, f"e{len(ejercicios) + 1}"))

        self.ultimo_registro = reg
        return Practica(
            perfil_id=perfil.id,
            nivel=perfil.nivel_estimado,
            ejercicios=ejercicios,
            metadatos=MetadatosPractica(
                modelo=getattr(self.llm, "nombre", "desconocido"),
                modo=modo,
                llamadas_llm=reg.llamadas,
                segundos=round(time.time() - inicio, 2),
                descartados=reg.descartados,
                nivel_ejercicios=None if valor_nivel is None else round(valor_nivel, 2),
                errores=reg.errores,
            ),
        )
