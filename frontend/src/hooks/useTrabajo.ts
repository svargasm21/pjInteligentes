import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ErrorCliente } from '../api/cliente'
import type { ErrorApi, EstadoTrabajo, TrabajoCreado } from '../api/tipos'

export const INTERVALO_TRABAJO_MS = 2_000
/** Plazo total en el frontend: espera (≤ 240 s) + proceso + 15 s (api.md §1). */
export const PLAZO_TOTAL_S = { voz: 240 + 120 + 15, practica: 240 + 420 + 15 } as const
const FALLOS_SEGUIDOS_MAX = 3

export type FaseTrabajo = 'reposo' | 'creando' | 'sondeando' | 'listo' | 'error'

export interface VistaTrabajo {
  fase: FaseTrabajo
  /** Último estado devuelto por la pasarela (posición, progreso, resultado). */
  estado: EstadoTrabajo | null
  error: ErrorApi | null
  /** Segundos transcurridos desde que se creó el trabajo (se actualiza en cada sondeo). */
  segundos: number
  /** Marca de tiempo (ms) en que empezó el trabajo, para un cronómetro que avance cada segundo. */
  iniciadoEn: number | null
  iniciar: (crear: () => Promise<TrabajoCreado>) => Promise<void>
  reiniciar: () => void
}

interface Opciones {
  tipo: 'voz' | 'practica'
  intervaloMs?: number
  plazoTotalS?: number
  /** Se llama con el error al crear el trabajo (p. ej. para refrescar el estado del motor). */
  alFallarCreacion?: (e: ErrorCliente) => void
}

/**
 * Crea un trabajo y lo sondea cada 2 s hasta `listo` o `error`, o hasta agotar el plazo total.
 * Si la pasarela falla 3 veces seguidas al consultar, se detiene con un error.
 */
export function useTrabajo({
  tipo,
  intervaloMs = INTERVALO_TRABAJO_MS,
  plazoTotalS,
  alFallarCreacion,
}: Opciones): VistaTrabajo {
  const plazoS = plazoTotalS ?? PLAZO_TOTAL_S[tipo]
  const [fase, setFase] = useState<FaseTrabajo>('reposo')
  const [estado, setEstado] = useState<EstadoTrabajo | null>(null)
  const [error, setError] = useState<ErrorApi | null>(null)
  const [segundos, setSegundos] = useState(0)
  const [iniciadoEn, setIniciadoEn] = useState<number | null>(null)

  // Cada ejecución tiene un número; cambiarlo cancela el sondeo anterior.
  const ejecucion = useRef(0)
  const temporizador = useRef<ReturnType<typeof setTimeout> | null>(null)
  const alFallar = useRef(alFallarCreacion)
  useEffect(() => {
    alFallar.current = alFallarCreacion
  })

  const detener = useCallback(() => {
    ejecucion.current += 1
    if (temporizador.current) clearTimeout(temporizador.current)
    temporizador.current = null
  }, [])

  useEffect(() => detener, [detener])

  const reiniciar = useCallback(() => {
    detener()
    setFase('reposo')
    setEstado(null)
    setError(null)
    setSegundos(0)
    setIniciadoEn(null)
  }, [detener])

  const iniciar = useCallback(
    async (crear: () => Promise<TrabajoCreado>) => {
      detener()
      const mia = ejecucion.current
      const inicio = Date.now()
      setFase('creando')
      setEstado(null)
      setError(null)
      setSegundos(0)
      setIniciadoEn(inicio)

      let creado: TrabajoCreado
      try {
        creado = await crear()
      } catch (e) {
        if (ejecucion.current !== mia) return
        const err =
          e instanceof ErrorCliente
            ? e
            : new ErrorCliente(0, 'error', 'No pude enviar el trabajo. Prueba de nuevo.')
        alFallar.current?.(err)
        setError({ codigo: err.codigo, mensaje: err.message })
        setFase('error')
        return
      }
      if (ejecucion.current !== mia) return
      setFase('sondeando')
      setEstado({
        id: creado.id,
        tipo: creado.tipo,
        estado: creado.estado,
        posicion: creado.posicion,
        segundos: 0,
      })

      let fallos = 0
      const ciclo = async () => {
        if (ejecucion.current !== mia) return
        const transcurrido = (Date.now() - inicio) / 1000
        setSegundos(transcurrido)
        if (transcurrido > plazoS) {
          setError({
            codigo: 'tiempo_agotado',
            mensaje: 'El análisis tardó demasiado. Prueba de nuevo en un momento.',
          })
          setFase('error')
          return
        }
        try {
          const t = await api.trabajo(creado.id)
          if (ejecucion.current !== mia) return
          fallos = 0
          setEstado(t)
          if (t.estado === 'listo') {
            setFase('listo')
            return
          }
          if (t.estado === 'error') {
            setError(
              t.error ?? { codigo: 'error_interno', mensaje: 'El análisis falló. Prueba de nuevo.' },
            )
            setFase('error')
            return
          }
        } catch (e) {
          if (ejecucion.current !== mia) return
          const err = e instanceof ErrorCliente ? e : null
          // 401 lo gestiona la app (vuelve al código); 404 no se arregla reintentando.
          const definitivo = err !== null && (err.status === 401 || err.status === 404)
          fallos += 1
          if (definitivo || fallos >= FALLOS_SEGUIDOS_MAX) {
            setError({
              codigo: err?.codigo ?? 'red',
              mensaje: err?.message ?? 'Perdí la conexión con el servidor. Prueba de nuevo.',
            })
            setFase('error')
            return
          }
        }
        temporizador.current = setTimeout(() => void ciclo(), intervaloMs)
      }
      temporizador.current = setTimeout(() => void ciclo(), intervaloMs)
    },
    [detener, intervaloMs, plazoS],
  )

  return { fase, estado, error, segundos, iniciadoEn, iniciar, reiniciar }
}
