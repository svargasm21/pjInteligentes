import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { api, ErrorCliente } from '../api/cliente'
import type { IdiomaInfo, Nivel, ResultadoNivel, TextoEjemplo } from '../api/tipos'
import { Alerta } from '../componentes/Alerta'
import { Encabezado } from '../componentes/Encabezado'
import { Icono } from '../componentes/Icono'
import { MotivoMotor } from '../componentes/MotivoMotor'
import { ResultadoNivelVista } from '../componentes/ResultadoNivelVista'
import { SelectorIdioma } from '../componentes/SelectorIdioma'
import type { IdiomaElegido } from '../componentes/SelectorIdioma'
import { llevarA } from '../enfoque'
import { motivoNoDisponible, useSalud } from '../hooks/useSalud'
import { PALABRAS_MINIMAS, PALABRAS_MODELO, contarPalabras, nombreIdioma } from '../textos'

export const MAX_TEXTO = 6000

const TITULO_ERROR: Record<string, string> = {
  tiempo_agotado: 'El motor tardó demasiado en responder',
  motor_ocupado: 'Ya hay un análisis en curso',
  trabajo_en_curso: 'Ya hay un análisis en curso',
}

export function AnalizarTexto({
  idiomas,
  ejemplos,
  alNivel,
  alPracticar,
}: {
  idiomas: IdiomaInfo[]
  ejemplos: TextoEjemplo[]
  alNivel: (n: Nivel) => void
  alPracticar: (n: Nivel) => void
}) {
  const { salud, errorSalud, refrescar } = useSalud()
  const [texto, setTexto] = useState('')
  const [idioma, setIdioma] = useState<IdiomaElegido>('auto')
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState<ErrorCliente | string | null>(null)
  const [resultado, setResultado] = useState<ResultadoNivel | null>(null)
  const titulo = useRef<HTMLHeadingElement>(null)
  const campo = useRef<HTMLTextAreaElement>(null)

  const motivo = motivoNoDisponible(salud, errorSalud, 'texto')
  const palabras = contarPalabras(texto)
  const puedeEnviar = texto.trim().length > 0 && !cargando && motivo === null

  useEffect(() => {
    if (resultado) llevarA(titulo.current)
  }, [resultado])

  function cargarEjemplo(e: TextoEjemplo) {
    setTexto(e.texto)
    setIdioma(e.idioma)
    setResultado(null)
    setError(null)
  }

  async function analizar() {
    if (!puedeEnviar) return
    setCargando(true)
    setError(null)
    setResultado(null)
    try {
      const r = await api.nivel(texto, idioma)
      setResultado(r)
      if (r.nivel) alNivel(r.nivel)
    } catch (e) {
      if (e instanceof ErrorCliente) {
        setError(e)
        if (e.status === 503) void refrescar()
      } else {
        setError('No pude analizar el texto. Prueba de nuevo.')
      }
    } finally {
      setCargando(false)
    }
  }

  function otroTexto() {
    setTexto('')
    setIdioma('auto')
    setResultado(null)
    setError(null)
    campo.current?.focus()
  }

  const ejemploConNivel = ejemplos.find((e) => salud?.idiomas_nivel.includes(e.idioma))
  const mensajeError = error instanceof ErrorCliente ? error.message : error
  const tituloError = error instanceof ErrorCliente ? (TITULO_ERROR[error.codigo] ?? 'No pude analizar el texto') : 'No pude analizar el texto'
  const corto = palabras > 0 && palabras < PALABRAS_MINIMAS

  return (
    <div className="pagina-vista">
      <Encabezado sobretitulo="Texto escrito" titulo="Analizar un texto">
        Escribe o pega un párrafo de {PALABRAS_MINIMAS} palabras o más. Cuanto más largo (hasta unas {PALABRAS_MODELO}{' '}
        palabras), más fiable.
      </Encabezado>

      <div className="dos-columnas">
        <form className="tarjeta pila" aria-label="Texto a analizar" onSubmit={(ev: FormEvent) => {
            ev.preventDefault()
            void analizar()
          }}>
          {ejemplos.length > 0 && (
            <div className="pila-s">
              <span className="etiqueta" id="ej-titulo">
                <Icono nombre="chispa" /> Prueba con un ejemplo
              </span>
              <div className="chips" role="group" aria-labelledby="ej-titulo">
                {ejemplos.map((e) => (
                  <button key={e.id} className="chip" type="button" onClick={() => cargarEjemplo(e)}>
                    <span className="idioma">{e.idioma}</span>
                    {e.titulo}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="campo">
            <label htmlFor="texto">Tu texto</label>
            <textarea
              id="texto"
              ref={campo}
              className="area"
              value={texto}
              maxLength={MAX_TEXTO}
              onChange={(e) => setTexto(e.target.value)}
              placeholder="Por ejemplo: «El verano pasado viajé con mis amigos a…»"
              aria-describedby="contador"
            />
            <div id="contador" className="pila-s">
              <div className="contador">
                <span>
                  <strong className="num">{palabras}</strong> {palabras === 1 ? 'palabra' : 'palabras'}
                  {corto && (
                    <>
                      {' '}
                      · <span className="aviso-texto">mejor {PALABRAS_MINIMAS} o más</span>
                    </>
                  )}
                </span>
                <span className="num">El modelo lee ~{PALABRAS_MODELO}</span>
              </div>
              <div className={corto ? 'medidor-palabras medidor-aviso' : 'medidor-palabras'} aria-hidden="true">
                <span style={{ width: `${Math.min(100, (palabras / PALABRAS_MODELO) * 100)}%` }} />
              </div>
            </div>
          </div>

          <SelectorIdioma
            id="idioma-texto"
            etiqueta="Idioma del texto"
            idiomas={idiomas}
            valor={idioma}
            alCambiar={setIdioma}
            idiomasNivel={salud?.idiomas_nivel}
          />

          <div className="pila-s">
            {cargando ? (
              <button type="submit" className="boton boton-ancho" aria-disabled="true">
                <span className="girador" aria-hidden="true" />
                Analizando…
              </button>
            ) : (
              <button
                type="submit"
                className="boton boton-ancho"
                disabled={!puedeEnviar}
                aria-describedby={motivo ? 'motivo-texto' : texto.trim() ? undefined : 'ayuda-texto'}
              >
                <Icono nombre="grafico" />
                Analizar texto
              </button>
            )}
            {motivo ? (
              <MotivoMotor id="motivo-texto" funcion="texto" />
            ) : (
              texto.trim().length === 0 && (
                <p className="ayuda" id="ayuda-texto">
                  Escribe o pega un texto, o elige un ejemplo, para empezar.
                </p>
              )
            )}
          </div>
        </form>

        <div className="pegajoso resultado-pegajoso" aria-live="polite">
          {cargando ? (
            <section className="tarjeta tarjeta-protagonista pila" aria-busy="true" aria-label="Analizando">
              <div className="nivel-cabeza" aria-hidden="true">
                <span className="esqueleto esq-circulo" />
                <div className="pila-s">
                  <span className="esqueleto esq-linea" style={{ width: '60%', height: 22 }} />
                  <span className="esqueleto esq-linea" style={{ width: '90%' }} />
                  <span className="esqueleto esq-linea" style={{ width: '75%' }} />
                </div>
              </div>
              <div className="pila-s" aria-hidden="true">
                {Array.from({ length: 6 }, (_, i) => (
                  <span key={i} className="esqueleto esq-linea" />
                ))}
              </div>
              <p role="status" className="peq suave">
                Analizando el texto… suele tardar unos 5 segundos.
              </p>
            </section>
          ) : error ? (
            <Alerta
              titulo={tituloError}
              acciones={
                <button
                  type="button"
                  className="boton boton-secundario boton-peq"
                  onClick={() => void analizar()}
                  disabled={!puedeEnviar}
                >
                  <Icono nombre="repetir" />
                  Reintentar
                </button>
              }
            >
              {mensajeError} Tu texto sigue aquí.
            </Alerta>
          ) : resultado ? (
            <ResultadoNivelVista
              resultado={resultado}
              tituloRef={titulo}
              alPracticar={alPracticar}
              alOtro={otroTexto}
              ejemplo={
                ejemploConNivel
                  ? {
                      etiqueta: `Probar con un ejemplo en ${nombreIdioma(ejemploConNivel.idioma)}`,
                      alElegir: () => cargarEjemplo(ejemploConNivel),
                    }
                  : null
              }
            />
          ) : (
            <section className="tarjeta resultado-vacio" aria-label="Resultado">
              <svg className="ilustracion" viewBox="0 0 120 120" aria-hidden="true">
                <circle cx="60" cy="60" r="48" fill="none" stroke="var(--color-barra-pista)" strokeWidth="12" />
                <path d="M60 12a48 48 0 0 1 45 31" fill="none" stroke="var(--color-acento)" strokeWidth="12" strokeLinecap="round" />
                <text x="60" y="70" textAnchor="middle" fontSize="30" fontWeight="800" fill="var(--color-texto-suave)" fontFamily="system-ui">
                  ?
                </text>
              </svg>
              <div className="pila-s">
                <h2>Tu nivel aparecerá aquí</h2>
                <p className="peq">
                  Verás el nivel estimado (A1–C2), la probabilidad de cada nivel y los avisos del modelo.
                </p>
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  )
}
