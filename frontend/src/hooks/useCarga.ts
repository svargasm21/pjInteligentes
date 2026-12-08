import { useCallback, useEffect, useRef, useState } from 'react'
import { ErrorCliente } from '../api/cliente'

export interface Carga<T> {
  datos: T | null
  cargando: boolean
  error: string | null
  recargar: () => void
}

/** Carga un recurso al montar, con estados de carga y error y reintento. */
export function useCarga<T>(buscar: () => Promise<T>): Carga<T> {
  const [datos, setDatos] = useState<T | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const vivo = useRef(true)
  const buscarRef = useRef(buscar)
  useEffect(() => {
    buscarRef.current = buscar
  })

  const ejecutar = useCallback(() => {
    buscarRef
      .current()
      .then((d) => {
        if (!vivo.current) return
        setDatos(d)
        setError(null)
      })
      .catch((e: unknown) => {
        if (!vivo.current) return
        setError(e instanceof ErrorCliente ? e.message : 'No pude cargar los datos.')
      })
      .finally(() => {
        if (vivo.current) setCargando(false)
      })
  }, [])

  useEffect(() => {
    vivo.current = true
    ejecutar()
    return () => {
      vivo.current = false
    }
  }, [ejecutar])

  const recargar = useCallback(() => {
    setCargando(true)
    ejecutar()
  }, [ejecutar])

  return { datos, cargando, error, recargar }
}
