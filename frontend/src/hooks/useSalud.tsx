import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api, ErrorCliente } from '../api/cliente'
import type { EstadoServicio } from '../api/tipos'

export const INTERVALO_SALUD_MS = 15_000

export type Funcion = keyof EstadoServicio['funciones']

interface ValorSalud {
  salud: EstadoServicio | null
  /** Mensaje si no se pudo consultar `/api/salud`. */
  errorSalud: string | null
  /** Marca de tiempo (ms) en que llegó `salud`, para contar el tiempo "encendiendo". */
  recibidoEn: number
  refrescar: () => Promise<void>
  encender: () => Promise<void>
  encendiendoAhora: boolean
  errorEncender: string | null
}

const Contexto = createContext<ValorSalud | null>(null)

/**
 * Sondea `/api/salud` cada 15 s, solo con la pestaña visible (RF-12). No despierta la GPU:
 * la pasarela responde desde su caché.
 */
export function SaludProvider({
  children,
  intervaloMs = INTERVALO_SALUD_MS,
}: {
  children: ReactNode
  intervaloMs?: number
}) {
  const [salud, setSalud] = useState<EstadoServicio | null>(null)
  const [errorSalud, setErrorSalud] = useState<string | null>(null)
  const [recibidoEn, setRecibidoEn] = useState(0)
  const [encendiendoAhora, setEncendiendoAhora] = useState(false)
  const [errorEncender, setErrorEncender] = useState<string | null>(null)
  const vivo = useRef(true)

  const refrescar = useCallback(async () => {
    try {
      const s = await api.salud()
      if (!vivo.current) return
      setSalud(s)
      setRecibidoEn(Date.now())
      setErrorSalud(null)
    } catch (e) {
      if (!vivo.current) return
      setErrorSalud(
        e instanceof ErrorCliente ? e.message : 'No pude comprobar el estado del motor de IA.',
      )
    }
  }, [])

  const encender = useCallback(async () => {
    setEncendiendoAhora(true)
    setErrorEncender(null)
    try {
      const s = await api.encender()
      if (!vivo.current) return
      setSalud(s)
      setRecibidoEn(Date.now())
      setErrorSalud(null)
    } catch (e) {
      if (!vivo.current) return
      setErrorEncender(
        e instanceof ErrorCliente ? e.message : 'No pude encender el motor de IA. Prueba de nuevo.',
      )
    } finally {
      if (vivo.current) setEncendiendoAhora(false)
    }
  }, [])

  useEffect(() => {
    vivo.current = true
    // El primer sondeo es asíncrono: no se llama a setState de forma síncrona en el efecto.
    const inicial = setTimeout(() => void refrescar(), 0)
    const id = setInterval(() => {
      if (document.visibilityState === 'visible') void refrescar()
    }, intervaloMs)
    const alVolver = () => {
      if (document.visibilityState === 'visible') void refrescar()
    }
    document.addEventListener('visibilitychange', alVolver)
    return () => {
      vivo.current = false
      clearTimeout(inicial)
      clearInterval(id)
      document.removeEventListener('visibilitychange', alVolver)
    }
  }, [refrescar, intervaloMs])

  const valor = useMemo(
    () => ({ salud, errorSalud, recibidoEn, refrescar, encender, encendiendoAhora, errorEncender }),
    [salud, errorSalud, recibidoEn, refrescar, encender, encendiendoAhora, errorEncender],
  )
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>
}

export function useSalud(): ValorSalud {
  const v = useContext(Contexto)
  if (!v) throw new Error('useSalud debe usarse dentro de SaludProvider')
  return v
}

const SI_APAGADO: Record<Funcion, string> = {
  texto: 'Enciéndelo para usar esta función (tarda 1–2 minutos).',
  voz: 'Puedes grabar ya; para analizar, enciéndelo (tarda 1–2 minutos).',
  practica: 'Tu selección se mantiene; enciéndelo para generar (tarda 1–2 minutos).',
  calificar: 'Enciéndelo para comprobar tus respuestas (tarda 1–2 minutos).',
}

/** Motivo por el que una función no está disponible, o `null` si lo está (RF-13). */
export function motivoNoDisponible(
  salud: EstadoServicio | null,
  errorSalud: string | null,
  funcion: Funcion,
): string | null {
  if (!salud) return errorSalud ?? 'Comprobando el estado del motor de IA…'
  if (salud.funciones[funcion]) return null
  if (salud.motor === 'encendiendo') {
    return 'El motor de IA se está encendiendo (1–2 minutos). Esta función se activará sola cuando esté listo.'
  }
  if (salud.motor === 'apagado') {
    return salud.puede_encender
      ? `El motor de IA está apagado. ${SI_APAGADO[funcion]}`
      : 'El motor de IA no está disponible ahora.'
  }
  return salud.mensaje || 'Esta función no está disponible ahora.'
}
