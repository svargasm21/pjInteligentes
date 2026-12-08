"""Esquemas de la API web (docs/web/api.md §2). Componen los modelos de `gapwise.dominio.contratos`.

Los límites vienen de `gapwise.api.comun.limites`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from gapwise.dominio.contratos import (
    Ejercicio,
    MedidasFluidez,
    ModoPractica,
    Nivel,
    PerfilDebilidades,
    Practica,
    Transcripcion,
)
from gapwise.dominio.categorias import Categoria
from gapwise.api.comun import limites

CodigoIdioma = Literal["en", "es", "de", "fr", "pt", "it"]
EstadoMotorUI = Literal["apagado", "encendiendo", "listo"]
TipoTrabajo = Literal["voz", "practica"]
EstadoDeTrabajo = Literal["en_cola", "procesando", "listo", "error"]

AVISO_ESTIMACION = "Es una estimación del nivel del texto, no certifica el nivel de una persona."


class _Base(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


# ------------------------------------------------------------- Errores y acceso


class ErrorApi(_Base):
    codigo: str
    mensaje: str


class SolicitudAcceso(_Base):
    codigo: str = Field(min_length=1, max_length=limites.CODIGO_ACCESO_MAX)


class EstadoSesion(_Base):
    activa: bool
    expira: datetime | None = None


# --------------------------------------------------------------- Catálogos


class IdiomaInfo(_Base):
    codigo: CodigoIdioma
    nombre: str


class CategoriaInfo(_Base):
    id: Categoria
    etiqueta_es: str
    descripcion_es: str
    desaconsejada: bool


class TextoEjemplo(_Base):
    id: str
    idioma: CodigoIdioma
    titulo: str
    texto: str


# ------------------------------------------------------------------ Estado


class Funciones(_Base):
    texto: bool
    voz: bool
    practica: bool
    calificar: bool


class EstadoServicio(_Base):
    motor: EstadoMotorUI
    mensaje: str
    puede_encender: bool
    funciones: Funciones
    idiomas_nivel: list[CodigoIdioma]
    encendiendo_desde_s: float | None = None
    comprobado: datetime


# ------------------------------------------------------------------- Texto


class SolicitudNivel(_Base):
    texto: str = Field(min_length=limites.TEXTO_MIN, max_length=limites.TEXTO_MAX)
    idioma: CodigoIdioma | Literal["auto"] = "auto"


class ResultadoNivel(_Base):
    nivel: Nivel | None = None  # None si el idioma no se puede estimar (RF-09)
    vecinos: list[Nivel] = Field(default_factory=list)
    probabilidades: dict[Nivel, float] = Field(default_factory=dict)  # vacío si nivel es None
    nivel_esperado: float | None = None
    palabras: int = Field(ge=0)
    idioma: CodigoIdioma | None = None
    idioma_detectado: CodigoIdioma | None = None
    confianza_idioma: float | None = None
    estimador: str  # "xlm-r" | "roberta (solo inglés)" | "falso"
    avisos: list[str] = Field(default_factory=list)
    aviso_estimacion: str = AVISO_ESTIMACION


# --------------------------------------------------------------------- Voz


class ResultadoVoz(_Base):
    transcripcion: Transcripcion  # palabras con es_muletilla marcado
    fluidez: MedidasFluidez | None = None
    idiomas_por_tiempo: dict[str, float] = Field(default_factory=dict)
    nivel: ResultadoNivel | None = None
    avisos: list[str] = Field(default_factory=list)


# --------------------------------------------------------- Práctica y calificación


MENSAJE_CATEGORIAS = f"Elige entre {limites.CATEGORIAS_MIN} y {limites.CATEGORIAS_MAX} debilidades."


class SolicitudPractica(_Base):
    """Con `modo="generico"` las categorías se ignoran (la lista puede ir vacía); con
    `modo="personalizado"` hay que elegir entre 1 y 3, sin repetir."""

    categorias: list[Categoria] = Field(max_length=limites.CATEGORIAS_MAX)
    nivel: Nivel
    modo: ModoPractica = "personalizado"

    @model_validator(mode="after")
    def _validar_categorias(self) -> SolicitudPractica:
        if len(set(self.categorias)) != len(self.categorias):
            raise ValueError("categorias no puede tener elementos repetidos")
        if self.modo == "personalizado" and len(self.categorias) < limites.CATEGORIAS_MIN:
            raise ValueError(MENSAJE_CATEGORIAS)
        return self


class SolicitudPracticaMotor(_Base):
    perfil: PerfilDebilidades
    modo: ModoPractica = "personalizado"


class SolicitudCalificar(_Base):
    ejercicio: Ejercicio
    respuesta: str = Field(max_length=limites.RESPUESTA_MAX)

    @field_validator("ejercicio")
    @classmethod
    def _limites_del_ejercicio(cls, v: Ejercicio) -> Ejercicio:
        if len(v.enunciado) > limites.ENUNCIADO_MAX:
            raise ValueError(f"enunciado supera {limites.ENUNCIADO_MAX} caracteres")
        if len(v.respuestas_validas) > limites.RESPUESTAS_VALIDAS_MAX:
            raise ValueError(f"respuestas_validas tiene más de {limites.RESPUESTAS_VALIDAS_MAX} elementos")
        if any(len(r) > limites.RESPUESTA_VALIDA_MAX for r in v.respuestas_validas):
            raise ValueError(f"una respuesta válida supera {limites.RESPUESTA_VALIDA_MAX} caracteres")
        return v


# ----------------------------------------------------------------- Trabajos


class TrabajoCreado(_Base):
    id: str
    tipo: TipoTrabajo
    estado: EstadoDeTrabajo
    posicion: int = Field(ge=0)


class EstadoTrabajo(_Base):
    id: str
    tipo: TipoTrabajo
    estado: EstadoDeTrabajo
    posicion: int | None = None
    progreso: str | None = None
    segundos: float = 0.0
    error: ErrorApi | None = None
    voz: ResultadoVoz | None = None  # según tipo, cuando estado == "listo"
    practica: Practica | None = None


# ------------------------------------------------------- Solo motor -> pasarela


class EstadoModelo(_Base):
    cargado: bool
    nombre: str | None = None
    detalle: str | None = None


class EstadoMotor(_Base):
    clasificador: EstadoModelo
    idiomas_clasificador: list[CodigoIdioma]
    voz: EstadoModelo
    practica: EstadoModelo
    calificacion: EstadoModelo
    en_cola: int = Field(ge=0)
    procesando: TipoTrabajo | None = None
    version: str
