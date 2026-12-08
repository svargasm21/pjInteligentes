import { NIVELES } from '../api/tipos'
import type { Nivel } from '../api/tipos'

/** Segmentado A1…C2 (6 celdas iguales). */
export function SelectorNivel({ valor, alCambiar }: { valor: Nivel; alCambiar: (n: Nivel) => void }) {
  return (
    <fieldset className="segmentado segmentado-bloque">
      <legend className="solo-lector">Nivel</legend>
      {NIVELES.map((n) => (
        <label key={n}>
          <input type="radio" name="nivel-practica" value={n} checked={valor === n} onChange={() => alCambiar(n)} />
          {n}
        </label>
      ))}
    </fieldset>
  )
}
