import type { CodigoIdioma, IdiomaInfo } from '../api/tipos'
import { Icono } from './Icono'

export type IdiomaElegido = CodigoIdioma | 'auto'

/**
 * Selector de idioma. `segmentado` (texto): píldoras con «Detectar» y los idiomas; `lista` (voz): un
 * `select` que ahorra altura junto al grabador. Los idiomas sin estimación de nivel llevan la marca
 * «sin nivel» (texto, no solo color); siguen siendo elegibles.
 */
export function SelectorIdioma({
  id,
  idiomas,
  valor,
  alCambiar,
  idiomasNivel,
  variante = 'segmentado',
  etiqueta = 'Idioma',
}: {
  id: string
  idiomas: IdiomaInfo[]
  valor: IdiomaElegido
  alCambiar: (v: IdiomaElegido) => void
  /** Idiomas para los que el motor puede estimar nivel (RF-09); `undefined` si se desconoce. */
  idiomasNivel?: CodigoIdioma[]
  variante?: 'segmentado' | 'lista'
  etiqueta?: string
}) {
  const conocido = idiomasNivel !== undefined && idiomasNivel.length > 0
  const sinNivel = (c: CodigoIdioma) => conocido && !idiomasNivel.includes(c)

  if (variante === 'lista') {
    return (
      <div className="campo">
        <label htmlFor={id}>{etiqueta}</label>
        <select
          id={id}
          className="lista"
          value={valor}
          onChange={(e) => alCambiar(e.target.value as IdiomaElegido)}
        >
          <option value="auto">Detectar automáticamente</option>
          {idiomas.map((i) => (
            <option key={i.codigo} value={i.codigo}>
              {i.nombre}
              {sinNivel(i.codigo) ? ' (sin nivel)' : ''}
            </option>
          ))}
        </select>
        {valor !== 'auto' && sinNivel(valor) && (
          <p className="ayuda">
            El motor actual solo estima el nivel en {idiomasNivel?.join(', ')}. En este idioma no recibirás un
            nivel.
          </p>
        )}
      </div>
    )
  }

  const hayMarcas = idiomas.some((i) => sinNivel(i.codigo))
  return (
    <>
      <fieldset className="segmentado">
        <legend>{etiqueta}</legend>
        <label>
          <input
            type="radio"
            name={id}
            value="auto"
            checked={valor === 'auto'}
            onChange={() => alCambiar('auto')}
          />
          <Icono nombre="globo" />
          Detectar
        </label>
        {idiomas.map((i) => (
          <label key={i.codigo}>
            <input
              type="radio"
              name={id}
              value={i.codigo}
              checked={valor === i.codigo}
              onChange={() => alCambiar(i.codigo)}
              aria-describedby={sinNivel(i.codigo) ? `${id}-sin-nivel` : undefined}
            />
            {i.nombre}
            {sinNivel(i.codigo) && <span className="marca-sin-nivel">sin nivel</span>}
          </label>
        ))}
      </fieldset>
      {hayMarcas && (
        <p className="ayuda" id={`${id}-sin-nivel`}>
          «Sin nivel»: el motor actual no estima el nivel en ese idioma; verás el idioma y los avisos, pero
          ningún nivel.
        </p>
      )}
    </>
  )
}
