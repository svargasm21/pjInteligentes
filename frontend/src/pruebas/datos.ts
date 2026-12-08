import type {
  CategoriaInfo,
  EstadoServicio,
  EstadoTrabajo,
  IdiomaInfo,
  Practica,
  ResultadoNivel,
  TextoEjemplo,
} from '../api/tipos'
import { AVISO_ESTIMACION } from '../api/tipos'

export const IDIOMAS: IdiomaInfo[] = [
  { codigo: 'en', nombre: 'Inglés' },
  { codigo: 'es', nombre: 'Español' },
  { codigo: 'de', nombre: 'Alemán' },
  { codigo: 'fr', nombre: 'Francés' },
  { codigo: 'pt', nombre: 'Portugués' },
  { codigo: 'it', nombre: 'Italiano' },
]

const nombres: Record<string, string> = {
  tiempos_verbales: 'Tiempos verbales',
  forma_verbal: 'Forma verbal',
  concordancia: 'Concordancia',
  articulos_determinantes: 'Artículos y determinantes',
  preposiciones: 'Preposiciones',
  eleccion_palabra: 'Elección de palabra',
  orden_palabras: 'Orden de palabras',
  ortografia: 'Ortografía',
  puntuacion: 'Puntuación',
}

export const DEBILIDADES: CategoriaInfo[] = Object.entries(nombres).map(([id, etiqueta]) => ({
  id: id as CategoriaInfo['id'],
  etiqueta_es: etiqueta,
  descripcion_es: `Descripción de ${etiqueta.toLowerCase()}.`,
  desaconsejada: id === 'ortografia' || id === 'puntuacion',
}))

export const EJEMPLOS: TextoEjemplo[] = [
  { id: 'en-1', idioma: 'en', titulo: 'Un fin de semana', texto: 'Last weekend I went to the beach with my family.' },
]

function salud(parcial: Partial<EstadoServicio>): EstadoServicio {
  return {
    motor: 'listo',
    mensaje: 'El motor de IA está listo.',
    puede_encender: false,
    funciones: { texto: true, voz: true, practica: true, calificar: true },
    idiomas_nivel: ['en', 'es', 'de', 'fr', 'pt', 'it'],
    encendiendo_desde_s: null,
    comprobado: '2026-12-08T10:00:00Z',
    ...parcial,
  }
}

export const SALUD_LISTO = salud({})
export const SALUD_APAGADO = salud({
  motor: 'apagado',
  mensaje: 'El motor de IA está apagado.',
  puede_encender: true,
  funciones: { texto: false, voz: false, practica: false, calificar: false },
})
export const SALUD_APAGADO_SIN_ENCENDER = salud({
  motor: 'apagado',
  mensaje: 'El motor de IA no está disponible ahora.',
  puede_encender: false,
  funciones: { texto: false, voz: false, practica: false, calificar: false },
})
export const SALUD_ENCENDIENDO = salud({
  motor: 'encendiendo',
  mensaje: 'El motor de IA se está encendiendo.',
  funciones: { texto: false, voz: false, practica: false, calificar: false },
  encendiendo_desde_s: 20,
})

export const NIVEL_B1: ResultadoNivel = {
  nivel: 'B1',
  vecinos: ['A2', 'B2'],
  probabilidades: { A1: 0.01, A2: 0.2, B1: 0.625, B2: 0.15, C1: 0.01, C2: 0.005 },
  nivel_esperado: 3.1,
  palabras: 42,
  idioma: 'en',
  idioma_detectado: 'en',
  confianza_idioma: 0.98,
  estimador: 'falso',
  avisos: ['El texto es corto; el resultado es poco fiable.'],
  aviso_estimacion: AVISO_ESTIMACION,
}

export const NIVEL_NULO: ResultadoNivel = {
  nivel: null,
  vecinos: [],
  probabilidades: {},
  nivel_esperado: null,
  palabras: 20,
  idioma: 'de',
  idioma_detectado: 'de',
  confianza_idioma: 0.9,
  estimador: 'roberta (solo inglés)',
  avisos: ['No puedo estimar el nivel en alemán.'],
  aviso_estimacion: AVISO_ESTIMACION,
}

export const PRACTICA: Practica = {
  perfil_id: 'web-abc',
  nivel: 'B1',
  ejercicios: [
    {
      id: 'e1',
      tipo: 'completar',
      instruccion_es: 'Completa con la preposición correcta.',
      enunciado: 'She is interested ___ music.',
      respuestas_validas: ['in'],
      explicacion_es: 'Se usa "interested in".',
      debilidad: 'preposiciones',
      frase_del_usuario: false,
    },
    {
      id: 'e2',
      tipo: 'corregir',
      instruccion_es: 'Corrige la frase.',
      enunciado: 'He go to school.',
      respuestas_validas: ['He goes to school.'],
      explicacion_es: 'Tercera persona.',
      debilidad: 'forma_verbal',
      frase_del_usuario: false,
    },
  ],
  metadatos: { modelo: 'falso', modo: 'personalizado', llamadas_llm: 2, segundos: 3, descartados: 0, errores: [] },
}

export function trabajoListoPractica(id = 'trabajo-1'): EstadoTrabajo {
  return { id, tipo: 'practica', estado: 'listo', segundos: 3, practica: PRACTICA }
}

export function trabajoListoVoz(id = 'trabajo-voz'): EstadoTrabajo {
  return {
    id,
    tipo: 'voz',
    estado: 'listo',
    segundos: 8,
    voz: {
      transcripcion: { texto: 'Hola, yo vivo en Madrid.', palabras: [], idioma: 'es', motor: 'falso' },
      fluidez: {
        tiempo_habla_s: 12.5,
        palabras: 5,
        muletillas: 1,
        pausas_largas: 2,
        pausas_largas_por_minuto: 9.6,
        pausa_media_s: 0.8,
        palabras_por_minuto: 120,
        umbral_pausa_s: 0.5,
      },
      idiomas_por_tiempo: { es: 1 },
      nivel: { ...NIVEL_B1, idioma: 'es', idioma_detectado: 'es' },
      avisos: ['Audio con ruido de fondo.'],
    },
  }
}
