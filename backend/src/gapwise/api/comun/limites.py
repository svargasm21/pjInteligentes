"""Fuente única de límites y timeouts de la app web (docs/web/api.md §1).

La pasarela, el motor y los esquemas importan de aquí; ningún otro módulo repite estos números.
"""

from __future__ import annotations

import os

# ------------------------------------------------------------------- Cuerpos
CUERPO_JSON_MAX_BYTES = 64 * 1024
AUDIO_MAX_BYTES = 10 * 1024 * 1024

# --------------------------------------------------------------------- Texto
TEXTO_MIN = 1
TEXTO_MAX = 6000

# --------------------------------------------------------------------- Audio
AUDIO_MIN_S = 0.5
AUDIO_MAX_S = 150.0
AUDIO_GRABACION_MAX_S = 120.0  # tope de la UI
TIPOS_AUDIO: tuple[str, ...] = (
    "audio/webm",
    "audio/ogg",
    "audio/mp4",
    "audio/mpeg",
    "audio/wav",
    "audio/x-wav",
)

# ------------------------------------------------------------------ Práctica
CATEGORIAS_MIN = 1
CATEGORIAS_MAX = 3

# -------------------------------------------------------------- Calificación
RESPUESTA_MAX = 500
ENUNCIADO_MAX = 500
RESPUESTAS_VALIDAS_MAX = 10
RESPUESTA_VALIDA_MAX = 500

# ------------------------------------------------------------------- Acceso
CODIGO_ACCESO_MAX = 128  # lo que acepta el formulario
CODIGO_ACCESO_MIN_CONFIG = 12  # lo que exige la configuración al arrancar
INTENTOS_MAX = 5
VENTANA_INTENTOS_S = 600
SESION_HORAS = 8
NOMBRE_COOKIE = "__Host-gapwise"

# ------------------------------------------------------------------ Trabajos
TRABAJOS_ACTIVOS_POR_SESION = 1
COLA_MAX = 6
ESPERA_MAX_S = 240
RETENCION_RESULTADO_S = 600
SONDEO_TRABAJO_S = 2

# ------------------------------------------------------------------- Estado
CACHE_SALUD_S = 15
SONDEO_SALUD_S = 15
REPOSO_MOTOR_S = 600  # igual a scaledown_window de Modal
DESPERTAR_MAX_S = 240
DESPERTAR_INTENTO_S = 60  # lectura máxima de cada intento mientras se despierta (Modal responde 303 a los 150 s)
DESPERTAR_ESPERA_REINTENTO_S = 3.0
ENFRIAMIENTO_FALLO_S = 60  # tras un fallo el motor se muestra "no disponible" este tiempo y luego se vuelve a permitir encender

# ------------------------------------------------------------- Configuración
SECRETO_MIN_CONFIG = 32  # caracteres; `secrets.token_urlsafe(32)` da 43

# ---------------------------------------------------------------- Timeouts (s)
TIMEOUT_NAVEGADOR_TEXTO_S = 30
TIMEOUT_NAVEGADOR_VOZ_S = 60
TIMEOUT_NAVEGADOR_OTROS_S = 10
TIMEOUT_CONEXION_MOTOR_S = 10
TIMEOUT_SALUD_MOTOR_S = 5
TIMEOUT_NIVEL_S = 25
TIMEOUT_CALIFICAR_S = 15
TIMEOUT_CREAR_VOZ_S = 45
TIMEOUT_CREAR_PRACTICA_S = 10
TIMEOUT_CONSULTAR_TRABAJO_S = 10

# Proceso en el motor (provisional hasta V-02). Se ajustan con GAPWISE_LIMITE_*_S.
_LIMITES_PROCESO_S = {"texto": 15.0, "voz": 120.0, "practica": 420.0, "calificar": 10.0}
_VARIABLES_PROCESO = {
    "texto": "GAPWISE_LIMITE_TEXTO_S",
    "voz": "GAPWISE_LIMITE_VOZ_S",
    "practica": "GAPWISE_LIMITE_PRACTICA_S",
}
MARGEN_PLAZO_FRONTEND_S = 15


def limite_proceso_s(tipo: str, entorno: dict[str, str] | None = None) -> float:
    """Segundos máximos de proceso en el motor para `tipo` (texto, voz, practica, calificar).

    Una variable de entorno mal escrita o no positiva se ignora y se usa el valor por defecto.
    """
    if tipo not in _LIMITES_PROCESO_S:
        raise ValueError(f"Tipo de proceso desconocido: {tipo!r}")
    env = os.environ if entorno is None else entorno
    variable = _VARIABLES_PROCESO.get(tipo)
    if variable and variable in env:
        try:
            valor = float(env[variable])
        except ValueError:
            return _LIMITES_PROCESO_S[tipo]
        if valor > 0:
            return valor
    return _LIMITES_PROCESO_S[tipo]


def plazo_total_trabajo_s(tipo: str, entorno: dict[str, str] | None = None) -> float:
    """Plazo total que usa el frontend: espera + proceso + margen."""
    return ESPERA_MAX_S + limite_proceso_s(tipo, entorno) + MARGEN_PLAZO_FRONTEND_S
