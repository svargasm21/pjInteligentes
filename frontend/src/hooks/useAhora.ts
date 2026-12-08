import { useEffect, useState } from 'react'

/** Marca de tiempo (ms) que se actualiza cada segundo mientras `activo`; sirve para cronómetros. */
export function useAhora(activo: boolean): number {
  const [ahora, setAhora] = useState(() => Date.now())
  useEffect(() => {
    if (!activo) return
    const id = setInterval(() => setAhora(Date.now()), 1000)
    return () => clearInterval(id)
  }, [activo])
  return ahora
}
