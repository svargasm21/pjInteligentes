import { useAhora } from '../hooks/useAhora'
import { mmss } from '../formato'

/** Tiempo transcurrido desde `desde` (ms), con avance cada segundo. */
export function Cronometro({ desde }: { desde: number | null }) {
  const ahora = useAhora(desde !== null)
  if (desde === null) return null
  const s = Math.max(0, (ahora - desde) / 1000)
  return (
    <p className="cronometro num" role="timer" aria-live="off" aria-label={`Tiempo transcurrido ${mmss(s)}`}>
      {mmss(s)}
    </p>
  )
}
