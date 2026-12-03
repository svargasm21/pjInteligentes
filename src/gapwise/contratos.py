"""Contratos de datos (pydantic v2) que comparten todos los modulos y la app.

Todo lo que viaja entre modulos (perfil de debilidades, practica, transcripcion,
medidas de fluidez) se valida aqui. Se serializa a JSON con `.model_dump_json()`.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from gapwise.debilidades.categorias import Categoria

Nivel = Literal["A1", "A2", "B1", "B2", "C1", "C2"]
TipoEjercicio = Literal["completar", "corregir"]
ModoPractica = Literal["personalizado", "generico"]

HUECO = "___"


class _Base(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


# ---------------------------------------------------------------- Debilidades


class Evidencia(_Base):
    """Un error real del usuario.

    - oracion_original: tal como la escribio (puede tener otros errores).
    - oracion_con_error: con todos los demas errores corregidos, salvo este.
    - oracion_corregida: con todos los errores corregidos.
    """

    oracion_original: str
    oracion_con_error: str
    oracion_corregida: str
    fragmento: str
    correccion: str
    codigo: str


class Debilidad(_Base):
    categoria: Categoria
    conteo: int = Field(ge=0)
    por_100_palabras: float = Field(ge=0)
    evidencias: list[Evidencia] = Field(default_factory=list)


class PerfilDebilidades(_Base):
    id: str
    nivel_estimado: Nivel
    nivel_objetivo: Nivel
    debilidades: list[Debilidad]
    frases_del_usuario: list[str] = Field(default_factory=list)
    tema: str | None = None
    fuente: str = "manual"
    num_palabras: int = Field(default=0, ge=0)


# ----------------------------------------------------------------- Ejercicios


class EjercicioLLM(_Base):
    """Lo que el LLM debe devolver por ejercicio (esquema corto a proposito)."""

    tipo: TipoEjercicio
    instruccion_es: str = Field(min_length=1)
    enunciado: str = Field(min_length=1)
    respuestas_validas: list[str] = Field(min_length=1)
    explicacion_es: str = Field(min_length=1)

    @field_validator("respuestas_validas")
    @classmethod
    def _sin_vacias(cls, v: list[str]) -> list[str]:
        limpias = [r.strip() for r in v if r and r.strip()]
        if not limpias:
            raise ValueError("respuestas_validas no puede estar vacía")
        return limpias


class TandaLLM(_Base):
    ejercicios: list[EjercicioLLM] = Field(min_length=1)


class Ejercicio(EjercicioLLM):
    id: str
    debilidad: Categoria
    frase_del_usuario: bool = False


class MetadatosPractica(_Base):
    modelo: str
    modo: ModoPractica = "personalizado"
    llamadas_llm: int = 0
    segundos: float = 0.0
    descartados: int = 0
    nivel_ejercicios: float | None = None
    errores: list[str] = Field(default_factory=list)


class Practica(_Base):
    perfil_id: str
    nivel: Nivel
    ejercicios: list[Ejercicio]
    metadatos: MetadatosPractica


class Resultado(_Base):
    correcta: bool
    retroalimentacion_es: str
    respuesta_esperada: str


# ----------------------------------------------------------------------- Voz


class Palabra(_Base):
    texto: str
    inicio: float = Field(ge=0)
    fin: float = Field(ge=0)
    es_muletilla: bool = False
    probabilidad: float | None = None
    idioma: str | None = None  # idioma del segmento al que pertenece (modo mixto)


class Segmento(_Base):
    """Un tramo de habla continuo según Whisper, con el idioma detectado en ese tramo."""

    texto: str
    inicio: float = Field(ge=0)
    fin: float = Field(ge=0)
    idioma: str | None = None
    prob_idioma: float | None = None


class Transcripcion(_Base):
    texto: str
    palabras: list[Palabra] = Field(default_factory=list)
    idioma: str = "en"
    prob_idioma: float | None = None
    probabilidades_idioma: dict[str, float] = Field(default_factory=dict)
    segmentos: list[Segmento] = Field(default_factory=list)
    duracion_audio: float | None = None
    motor: str = "desconocido"


class MedidasFluidez(_Base):
    tiempo_habla_s: float
    palabras: int
    muletillas: int
    pausas_largas: int
    pausas_largas_por_minuto: float
    pausa_media_s: float
    palabras_por_minuto: float
    umbral_pausa_s: float
