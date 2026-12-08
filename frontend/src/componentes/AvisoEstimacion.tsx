import { AVISO_AUDIO, AVISO_ESTIMACION } from '../api/tipos'
import { Icono } from './Icono'

/**
 * Aviso fijo de RF-05: el nivel es una estimación del texto, no una certificación.
 * - `franja` (por defecto): el aviso completo con el del audio, fijo bajo la cabecera.
 * - `sello`: versión compacta junto a cada nivel.
 */
export function AvisoEstimacion({ variante = 'franja' }: { variante?: 'franja' | 'sello' }) {
  if (variante === 'sello') {
    return (
      <p className="aviso-sello" role="note">
        <Icono nombre="escudo" />
        <span>{AVISO_ESTIMACION}</span>
      </p>
    )
  }
  return (
    <p className="franja-aviso" role="note">
      <Icono nombre="escudo" />
      <span>
        {AVISO_ESTIMACION} {AVISO_AUDIO}
      </span>
    </p>
  )
}
