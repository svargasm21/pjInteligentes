import { NIVELES } from '../api/tipos'
import type { Nivel } from '../api/tipos'
import { porcentaje } from '../formato'

/** Lista ordinal A1→C2 en una sola escala; el nivel estimado va más oscuro, con contorno y en negrita. */
export function BarrasProbabilidad({
  probabilidades,
  nivel,
  idTitulo,
}: {
  probabilidades: Partial<Record<Nivel, number>>
  nivel: Nivel | null
  /** Id de un encabezado visible que titula la lista; sin él, la lista lleva su propia etiqueta. */
  idTitulo?: string
}) {
  return (
    <ul
      className="barras"
      aria-labelledby={idTitulo}
      aria-label={idTitulo ? undefined : 'Probabilidad por nivel'}
    >
      {NIVELES.map((n) => {
        const p = probabilidades[n] ?? 0
        return (
          <li key={n} className={n === nivel ? 'barra estimada' : 'barra'}>
            <span className="n">{n}</span>
            <span className="pista" aria-hidden="true">
              <span className="relleno" style={{ width: `${(p * 100).toFixed(1)}%` }} />
            </span>
            <span className="v">
              {porcentaje(p)}
              {n === nivel && <span className="solo-lector"> (nivel estimado)</span>}
            </span>
          </li>
        )
      })}
    </ul>
  )
}
