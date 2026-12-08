import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, DragEvent } from 'react'
import { api } from '../api/cliente'
import type { IdiomaInfo, Nivel } from '../api/tipos'
import { Alerta } from '../componentes/Alerta'
import { Cronometro } from '../componentes/Cronometro'
import { Encabezado } from '../componentes/Encabezado'
import { FluidezVista } from '../componentes/FluidezVista'
import { Grabador } from '../componentes/Grabador'
import { Icono } from '../componentes/Icono'
import { ListaAvisos } from '../componentes/ListaAvisos'
import { MotivoMotor } from '../componentes/MotivoMotor'
import { ResultadoNivelVista } from '../componentes/ResultadoNivelVista'
import { SelectorIdioma } from '../componentes/SelectorIdioma'
import type { IdiomaElegido } from '../componentes/SelectorIdioma'
import { Transcripcion, muletillasDe } from '../componentes/Transcripcion'
import { llevarA } from '../enfoque'
import { motivoNoDisponible, useSalud } from '../hooks/useSalud'
import { useTrabajo } from '../hooks/useTrabajo'
import { porcentaje } from '../formato'
import { capitalizar, nombreIdioma } from '../textos'

const MAX_BYTES = 10 * 1024 * 1024

function tamano(bytes: number): string {
  return bytes >= 1024 * 1024
    ? `${(bytes / (1024 * 1024)).toFixed(1).replace('.', ',')} MB`
    : `${Math.max(1, Math.round(bytes / 1024))} KB`
}

export function AnalizarVoz({
  idiomas,
  alNivel,
  alPracticar,
}: {
  idiomas: IdiomaInfo[]
  alNivel: (n: Nivel) => void
  alPracticar: (n: Nivel) => void
}) {
  const { salud, errorSalud, refrescar } = useSalud()
  const [audio, setAudio] = useState<Blob | null>(null)
  const [archivo, setArchivo] = useState<File | null>(null)
  const [claveGrabador, setClaveGrabador] = useState(0)
  const [errorArchivo, setErrorArchivo] = useState<string | null>(null)
  const [arrastrando, setArrastrando] = useState(false)
  const [idioma, setIdioma] = useState<IdiomaElegido>('auto')
  const [mixto, setMixto] = useState(false)
  const titulo = useRef<HTMLHeadingElement>(null)
  const trabajo = useTrabajo({
    tipo: 'voz',
    alFallarCreacion: (e) => {
      if (e.status === 503) void refrescar()
    },
  })

  const motivo = motivoNoDisponible(salud, errorSalud, 'voz')
  const ocupado = trabajo.fase === 'creando' || trabajo.fase === 'sondeando'
  const puedeEnviar = audio !== null && !ocupado && motivo === null

  const voz = trabajo.fase === 'listo' ? trabajo.estado?.voz : null
  const nivelFinal = voz?.nivel?.nivel ?? null
  useEffect(() => {
    if (nivelFinal) alNivel(nivelFinal)
  }, [nivelFinal, alNivel])
  useEffect(() => {
    if (voz) llevarA(titulo.current)
  }, [voz])

  function elegirArchivo(f: File | undefined) {
    setErrorArchivo(null)
    if (!f) return
    if (f.size > MAX_BYTES) {
      setErrorArchivo('El audio pasa de 10 MB. Graba como máximo 2 minutos.')
      return
    }
    setAudio(f)
    setArchivo(f)
    trabajo.reiniciar()
  }

  function alElegirArchivo(ev: ChangeEvent<HTMLInputElement>) {
    elegirArchivo(ev.target.files?.[0])
    ev.target.value = ''
  }

  function alSoltar(ev: DragEvent<HTMLLabelElement>) {
    ev.preventDefault()
    setArrastrando(false)
    if (!ocupado) elegirArchivo(ev.dataTransfer.files[0])
  }

  function descartarTodo() {
    setAudio(null)
    setArchivo(null)
    setErrorArchivo(null)
    setClaveGrabador((c) => c + 1)
    trabajo.reiniciar()
  }

  function enviar() {
    if (!audio || !puedeEnviar) return
    void trabajo.iniciar(() => api.voz(audio, idioma, mixto))
  }

  const est = trabajo.estado
  const terminado = trabajo.fase === 'listo' || trabajo.fase === 'error'
  const enCola = est?.estado === 'en_cola'

  const zonaSubida = (
    <label
      className={`zona-subir${arrastrando ? ' arrastrando' : ''}${ocupado ? ' zona-bloqueada' : ''}`}
      onDragOver={(ev) => {
        ev.preventDefault()
        if (!ocupado) setArrastrando(true)
      }}
      onDragLeave={() => setArrastrando(false)}
      onDrop={alSoltar}
    >
      <span className="burbuja" style={{ width: 44, height: 44 }}>
        <Icono nombre="subir" />
      </span>
      <span>
        <strong>Sube un archivo de audio</strong>
        <br />
        <span className="peq suave">webm, ogg, mp4, mp3 o wav · hasta 10 MB</span>
      </span>
      <input type="file" accept="audio/*" className="solo-lector" onChange={alElegirArchivo} disabled={ocupado} />
    </label>
  )

  return (
    <div className="pagina-vista">
      <Encabezado sobretitulo="Voz y fluidez" titulo="Analizar una grabación">
        Habla hasta 2 minutos sobre cualquier tema (por ejemplo, tu trabajo o tu último viaje) o sube un archivo de
        audio.
      </Encabezado>

      <div className="dos-columnas">
        <section className="tarjeta pila" aria-label="Entrada de audio">
          {archivo ? (
            <div className="grabador">
              <div className="reproductor" role="group" aria-label="Archivo elegido">
                <span className="burbuja" style={{ width: 40, height: 40, borderRadius: '50%' }}>
                  <Icono nombre="ondas" />
                </span>
                <span style={{ flex: 1, textAlign: 'left', minWidth: 0 }}>
                  <strong className="peq">{archivo.name}</strong>
                  <br />
                  <span className="peq suave">
                    {tamano(archivo.size)}
                    {archivo.type && ` · ${archivo.type}`}
                  </span>
                </span>
              </div>
              <div className="fila">
                <button type="button" className="boton boton-fantasma boton-peq" onClick={descartarTodo} disabled={ocupado}>
                  <Icono nombre="papelera" />
                  Descartar
                </button>
              </div>
            </div>
          ) : (
            <Grabador
              key={claveGrabador}
              deshabilitado={ocupado}
              alternativa={zonaSubida}
              alGrabar={(b) => {
                setAudio(b)
                setErrorArchivo(null)
                trabajo.reiniciar()
              }}
              alDescartar={() => {
                setAudio(null)
                trabajo.reiniciar()
              }}
            />
          )}
          {errorArchivo && (
            <Alerta titulo="Archivo demasiado grande" id="error-archivo">
              {errorArchivo}
            </Alerta>
          )}

          <div className="pila">
            <SelectorIdioma
              id="idioma-voz"
              variante="lista"
              etiqueta="Idioma de la grabación"
              idiomas={idiomas}
              valor={idioma}
              alCambiar={setIdioma}
              idiomasNivel={salud?.idiomas_nivel}
            />
            <label className="interruptor">
              <input type="checkbox" role="switch" checked={mixto} onChange={(e) => setMixto(e.target.checked)} />
              <span>
                <strong>Modo mixto</strong>
                <br />
                <span className="peq suave">
                  Activa si hablas en más de un idioma: detecto el idioma de cada tramo.
                </span>
              </span>
            </label>
          </div>

          <div className="pila-s">
            {ocupado ? (
              <button type="button" className="boton boton-ancho" aria-disabled="true">
                <span className="girador" aria-hidden="true" />
                Analizando…
              </button>
            ) : terminado && audio ? (
              <>
                <button type="button" className="boton boton-ancho" onClick={enviar} disabled={!puedeEnviar}>
                  <Icono nombre="ondas" />
                  Analizar grabación
                </button>
                <button type="button" className="boton boton-ancho boton-secundario" onClick={descartarTodo}>
                  <Icono nombre="micro" />
                  Nueva grabación
                </button>
              </>
            ) : (
              <button
                type="button"
                className="boton boton-ancho"
                onClick={enviar}
                disabled={!puedeEnviar}
                aria-describedby={motivo ? 'motivo-voz' : audio ? undefined : 'ayuda-voz'}
              >
                {puedeEnviar && <Icono nombre="ondas" />}
                Analizar grabación
              </button>
            )}
            {motivo ? (
              <MotivoMotor id="motivo-voz" funcion="voz" />
            ) : (
              !audio && (
                <p className="ayuda" id="ayuda-voz">
                  Graba o sube un audio para empezar.
                </p>
              )
            )}
          </div>
        </section>

        <div className="pegajoso resultado-pegajoso" aria-live="polite">
          {ocupado ? (
            <section className="tarjeta tarjeta-protagonista pila" aria-label="Progreso del análisis">
              <div className="motor-cabeza">
                <span className="burbuja burbuja-acento" style={{ width: 56, height: 56, borderRadius: 18 }}>
                  <Icono nombre="ondas" grande />
                </span>
                <div className="pila-s">
                  <p className="motor-estado">
                    <span className="punto punto-encendiendo" aria-hidden="true" />
                    {trabajo.fase === 'creando'
                      ? 'Enviando el audio'
                      : enCola
                        ? `En cola${est?.posicion ? ` · posición ${est.posicion}` : ''}`
                        : 'Analizando tu voz'}
                  </p>
                  <p className="suave peq" role="status">
                    {trabajo.fase === 'creando'
                      ? 'Subiendo tu audio…'
                      : enCola
                        ? 'Hay otras solicitudes antes que la tuya. Empezamos en cuanto terminen.'
                        : `${est?.progreso ? `${est.progreso}. ` : ''}Un análisis de voz puede tardar uno o dos minutos.`}
                  </p>
                </div>
                <Cronometro desde={trabajo.iniciadoEn} />
              </div>
              <div className="progreso progreso-indeterminado" role="progressbar" aria-label="Analizando la grabación">
                <span />
              </div>
              <ol className="pasos">
                <li className={trabajo.fase === 'creando' ? 'actual' : 'hecho'}>
                  <span className="marca-paso" aria-hidden={trabajo.fase === 'creando' ? true : undefined}>
                    {trabajo.fase !== 'creando' && <Icono nombre="check" />}
                  </span>
                  Audio enviado
                </li>
                {enCola && (
                  <li className="actual">
                    <span className="marca-paso" aria-hidden="true" />
                    En cola{est?.posicion ? ` (posición ${est.posicion})` : ''}
                  </li>
                )}
                {est?.estado === 'procesando' && (
                  <>
                    <li className="hecho">
                      <span className="marca-paso">
                        <Icono nombre="check" />
                      </span>
                      Turno asignado
                    </li>
                    <li className="actual">
                      <span className="marca-paso" aria-hidden="true" />
                      Procesando{est.progreso ? `: ${est.progreso}` : ''}
                    </li>
                  </>
                )}
                <li>
                  <span className="marca-paso" aria-hidden="true" />
                  Resultado
                </li>
              </ol>
              <p className="aviso-sello">
                <Icono nombre="escudo" />
                El audio se borra en cuanto termina la transcripción.
              </p>
            </section>
          ) : trabajo.fase === 'error' && trabajo.error ? (
            <Alerta
              titulo="No pude analizar la grabación"
              acciones={
                <button
                  type="button"
                  className="boton boton-secundario boton-peq"
                  onClick={enviar}
                  disabled={!puedeEnviar}
                >
                  <Icono nombre="repetir" />
                  Reintentar
                </button>
              }
            >
              <p>{trabajo.error.mensaje}</p>
              <p>
                {est ? 'El audio enviado ya se borró; tu' : 'Tu'} grabación sigue en tu navegador para reintentar.
              </p>
            </Alerta>
          ) : voz ? (
            <section className="tarjeta tarjeta-protagonista pila" aria-labelledby="res-voz">
              <div className="fila entre">
                <h2 id="res-voz" ref={titulo} tabIndex={-1} className="titulo-foco">
                  Resultado de la grabación
                </h2>
                <span className="etiqueta-peq etiqueta-exito">
                  <Icono nombre="check" />
                  Audio borrado
                </span>
              </div>

              <Transcripcion
                texto={voz.transcripcion.texto}
                palabras={voz.transcripcion.palabras ?? []}
                idioma={voz.transcripcion.idioma}
              />

              {voz.fluidez && (
                <FluidezVista
                  fluidez={voz.fluidez}
                  duracionAudio={voz.transcripcion.duracion_audio}
                  muletillas={muletillasDe(voz.transcripcion.palabras ?? [])}
                />
              )}

              <IdiomasPorTiempo reparto={voz.idiomas_por_tiempo ?? {}} />

              {voz.nivel ? (
                <ResultadoNivelVista resultado={voz.nivel} variante="voz" alPracticar={alPracticar} />
              ) : (
                <p className="peq suave">No se estimó el nivel de esta grabación.</p>
              )}
              <ListaAvisos avisos={voz.avisos ?? []} />
            </section>
          ) : (
            <section className="tarjeta resultado-vacio" aria-label="Resultado">
              <svg className="ilustracion" viewBox="0 0 120 120" aria-hidden="true">
                <circle cx="60" cy="60" r="50" fill="var(--color-primario-suave)" />
                <g fill="var(--color-primario)">
                  <rect x="30" y="52" width="6" height="16" rx="3" />
                  <rect x="42" y="40" width="6" height="40" rx="3" />
                  <rect x="54" y="30" width="6" height="60" rx="3" />
                  <rect x="66" y="44" width="6" height="32" rx="3" />
                  <rect x="78" y="36" width="6" height="48" rx="3" />
                </g>
                <rect x="90" y="54" width="6" height="12" rx="3" fill="var(--color-acento)" />
              </svg>
              <div className="pila-s">
                <h2>Aquí verás tu transcripción y fluidez</h2>
                <p className="peq">Palabras por minuto, pausas largas, muletillas resaltadas y nivel estimado.</p>
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  )
}

function IdiomasPorTiempo({ reparto }: { reparto: Record<string, number> }) {
  const entradas = Object.entries(reparto).sort((a, b) => b[1] - a[1])
  if (entradas.length < 2) return null
  return (
    <div className="pila-s">
      <h3 className="peq" id="idiomas-tiempo">
        Idiomas por tiempo
      </h3>
      <div className="reparto" role="img" aria-labelledby="idiomas-tiempo" aria-describedby="reparto-txt">
        {entradas.map(([k, v]) => (
          <span key={k} style={{ width: `${(v * 100).toFixed(1)}%` }} />
        ))}
      </div>
      <p id="reparto-txt" className="fila peq">
        {entradas.map(([k, v], i) => (
          <span key={k}>
            <span className={`punto punto-reparto punto-reparto-${Math.min(i, 2)}`} aria-hidden="true" />{' '}
            {capitalizar(nombreIdioma(k))} {porcentaje(v)}
          </span>
        ))}
      </p>
    </div>
  )
}
