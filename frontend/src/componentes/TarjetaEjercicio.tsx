import { Fragment, useState } from 'react'
import type { FormEvent } from 'react'
import { api, ErrorCliente } from '../api/cliente'
import type { Ejercicio, Resultado } from '../api/tipos'
import { capitalizar } from '../textos'
import { Alerta } from './Alerta'
import { Icono } from './Icono'

/** Enunciado con el hueco `___` dibujado como línea (con texto para lectores de pantalla). */
function Enunciado({ texto }: { texto: string }) {
  const partes = texto.split('___')
  return (
    <p className="enunciado" lang="en">
      {partes.map((p, i) => (
        <Fragment key={i}>
          {i > 0 && (
            <span className="hueco">
              <span className="solo-lector">hueco</span>
            </span>
          )}
          {p}
        </Fragment>
      ))}
    </p>
  )
}

export function TarjetaEjercicio({
  ejercicio,
  numero,
  etiquetaDebilidad,
  motivoBloqueo,
  idMotivo,
  alFallarMotor,
  alResultado,
}: {
  ejercicio: Ejercicio
  numero: number
  etiquetaDebilidad?: string
  /** Si no es `null`, la calificación está deshabilitada (el motivo se muestra aparte). */
  motivoBloqueo: string | null
  idMotivo?: string
  alFallarMotor?: () => void
  /** Avisa del resultado (`true`/`false`) o de que se vuelve a intentar (`null`). */
  alResultado?: (correcta: boolean | null) => void
}) {
  const [respuesta, setRespuesta] = useState('')
  const [resultado, setResultado] = useState<Resultado | null>(null)
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const idEntrada = `respuesta-${numero}`
  const comprobada = resultado?.correcta === true
  const clase = resultado ? (resultado.correcta ? 'ok' : 'mal') : ''

  async function enviar(ev: FormEvent) {
    ev.preventDefault()
    if (cargando || comprobada || !respuesta.trim() || motivoBloqueo !== null) return
    setCargando(true)
    setError(null)
    try {
      const r = await api.calificar(ejercicio, respuesta)
      setResultado(r)
      alResultado?.(r.correcta)
    } catch (e) {
      if (e instanceof ErrorCliente) {
        setError(e.message)
        if (e.status === 503) alFallarMotor?.()
      } else {
        setError('No pude calificar la respuesta. Prueba de nuevo.')
      }
    } finally {
      setCargando(false)
    }
  }

  function otraVez() {
    setResultado(null)
    alResultado?.(null)
  }

  const incorrecta = resultado !== null && !resultado.correcta

  return (
    <li className={`tarjeta ejercicio ${clase}`.trim()}>
      <div className="ejercicio-cabeza">
        <span className="ejercicio-num">
          Ejercicio {numero} · {ejercicio.tipo === 'completar' ? 'Completar' : 'Corregir'}
        </span>
        {etiquetaDebilidad && <span className="etiqueta-peq etiqueta-primario">{capitalizar(etiquetaDebilidad)}</span>}
      </div>
      <p className="peq">{ejercicio.instruccion_es}</p>
      <Enunciado texto={ejercicio.enunciado} />
      <form className="responder" onSubmit={(ev) => void enviar(ev)}>
        <div className="campo">
          <label htmlFor={idEntrada}>
            {ejercicio.tipo === 'completar' ? 'Palabra o frase que falta' : 'Frase corregida'}
          </label>
          <input
            id={idEntrada}
            className="entrada"
            type="text"
            lang="en"
            value={respuesta}
            maxLength={500}
            autoComplete="off"
            readOnly={comprobada}
            placeholder={ejercicio.tipo === 'corregir' ? 'Escribe la frase completa corregida' : undefined}
            onChange={(ev) => setRespuesta(ev.target.value)}
            aria-describedby={motivoBloqueo && idMotivo ? idMotivo : undefined}
          />
        </div>
        {incorrecta ? (
          <button type="button" className="boton boton-secundario" onClick={otraVez}>
            <Icono nombre="repetir" />
            Intentar otra vez
          </button>
        ) : comprobada ? (
          <button type="button" className="boton boton-secundario" disabled>
            Comprobada
          </button>
        ) : cargando ? (
          <button type="submit" className="boton" aria-disabled="true">
            <span className="girador" aria-hidden="true" />
            Comprobando…
          </button>
        ) : (
          <button type="submit" className="boton" disabled={!respuesta.trim() || motivoBloqueo !== null}>
            Comprobar
          </button>
        )}
      </form>
      {error && <Alerta>{error}</Alerta>}
      <div aria-live="polite">
        {resultado && (
          <div className={resultado.correcta ? 'retro retro-ok' : 'retro retro-mal'}>
            <span className="sello">
              <Icono nombre={resultado.correcta ? 'check' : 'cruz'} />
            </span>
            <strong>{resultado.correcta ? '¡Correcta!' : 'Incorrecta'}</strong>
            <p>{resultado.retroalimentacion_es}</p>
            {!resultado.correcta && (
              <p className="esperada">
                Respuesta esperada: <span lang="en">{resultado.respuesta_esperada}</span>
              </p>
            )}
          </div>
        )}
      </div>
    </li>
  )
}
