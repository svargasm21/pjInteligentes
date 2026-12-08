import type { Categoria, CategoriaInfo } from '../api/tipos'
import { capitalizar } from '../textos'

export const MAX_CATEGORIAS = 3

/** Indicador de cupo: 3 segmentos + texto «2 de 3 elegidos». */
export function Cupo({ cuantas }: { cuantas: number }) {
  return (
    <div className="cupo" role="status">
      <span className="cupo-puntos" aria-hidden="true">
        {Array.from({ length: MAX_CATEGORIAS }, (_, i) => (
          <i key={i} className={i < cuantas ? 'lleno' : undefined} />
        ))}
      </span>
      <span>
        {cuantas} de {MAX_CATEGORIAS}
        {cuantas === 0 ? '' : cuantas === MAX_CATEGORIAS ? ' · máximo' : ' elegidos'}
      </span>
    </div>
  )
}

/** Tarjetas-casilla de debilidades. Con 3 elegidas, el resto queda deshabilitado con explicación. */
export function SelectorDebilidades({
  categorias,
  seleccion,
  alCambiar,
}: {
  categorias: CategoriaInfo[]
  seleccion: Categoria[]
  alCambiar: (nueva: Categoria[]) => void
}) {
  const completo = seleccion.length >= MAX_CATEGORIAS

  function alternar(id: Categoria) {
    alCambiar(seleccion.includes(id) ? seleccion.filter((c) => c !== id) : [...seleccion, id])
  }

  return (
    <>
      <fieldset className="debilidades">
        <legend className="solo-lector">Temas a practicar (elige de 1 a 3)</legend>
        {categorias.map((c) => {
          const marcada = seleccion.includes(c.id)
          const idDesc = `desc-${c.id}`
          const idAviso = `aviso-${c.id}`
          return (
            <div key={c.id} className="debilidad">
              <input
                type="checkbox"
                id={`cat-${c.id}`}
                checked={marcada}
                disabled={completo && !marcada}
                onChange={() => alternar(c.id)}
                aria-describedby={c.desaconsejada ? `${idDesc} ${idAviso}` : idDesc}
              />
              <label className="nombre" htmlFor={`cat-${c.id}`}>
                {capitalizar(c.etiqueta_es)}
              </label>
              <span id={idDesc} className="desc">
                {c.descripcion_es}
              </span>
              {c.desaconsejada && (
                <span id={idAviso} className="etiqueta-peq etiqueta-aviso">
                  Desaconsejada
                </span>
              )}
            </div>
          )
        })}
      </fieldset>
      {completo && <p className="ayuda">Ya elegiste 3. Quita uno para cambiarlo por otro.</p>}
    </>
  )
}
