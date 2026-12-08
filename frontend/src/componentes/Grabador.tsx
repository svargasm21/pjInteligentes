import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { mmss } from '../formato'
import { Alerta } from './Alerta'
import { Icono } from './Icono'

export const MAX_GRABACION_S = 120
const AVISO_GRABACION_S = 105
const BARRAS_NIVEL = 14
const TIPOS_PREFERIDOS = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus']
const ONDA_ESTATICA = [30, 60, 45, 80, 35, 70, 50, 90, 40, 65, 30, 55, 75, 40, 60, 35]

type Fase = 'inactivo' | 'pidiendo' | 'grabando' | 'grabado'

function elegirTipo(): string | undefined {
  if (typeof MediaRecorder === 'undefined' || !MediaRecorder.isTypeSupported) return undefined
  return TIPOS_PREFERIDOS.find((t) => MediaRecorder.isTypeSupported(t))
}

interface ErrorGrabacion {
  titulo: string
  mensaje: string
}

function errorDe(e: unknown): ErrorGrabacion {
  const nombre = e instanceof DOMException ? e.name : ''
  if (nombre === 'NotAllowedError' || nombre === 'SecurityError') {
    return {
      titulo: 'Sin acceso al micrófono',
      mensaje:
        'No tengo permiso para usar el micrófono. Permítelo en el navegador y vuelve a pulsar «Grabar», o sube un archivo.',
    }
  }
  if (nombre === 'NotFoundError' || nombre === 'OverconstrainedError') {
    return { titulo: 'No hay micrófono', mensaje: 'No encontré ningún micrófono en este dispositivo.' }
  }
  return {
    titulo: 'No pude grabar',
    mensaje: 'No pude iniciar la grabación. Prueba de nuevo o sube un archivo de audio.',
  }
}

/**
 * Graba con MediaRecorder hasta 120 s. El permiso del micrófono se pide solo al pulsar «Grabar».
 * El audio queda en memoria como `Blob`; no se guarda en ningún almacenamiento del navegador.
 * El nivel de audio se mide en el navegador (Web Audio) y no se envía a ninguna parte.
 */
export function Grabador({
  alGrabar,
  alDescartar,
  deshabilitado = false,
  alternativa,
}: {
  alGrabar: (audio: Blob) => void
  alDescartar: () => void
  deshabilitado?: boolean
  /** Contenido que se ofrece (tras «o») mientras no hay grabación: p. ej. la zona de subida. */
  alternativa?: ReactNode
}) {
  const [fase, setFase] = useState<Fase>('inactivo')
  const [segundos, setSegundos] = useState(0)
  const [duracion, setDuracion] = useState(0)
  const [error, setError] = useState<ErrorGrabacion | null>(null)
  const [urlAudio, setUrlAudio] = useState<string | null>(null)
  const [reproduciendo, setReproduciendo] = useState(false)
  const grabadora = useRef<MediaRecorder | null>(null)
  const flujo = useRef<MediaStream | null>(null)
  const trozos = useRef<Blob[]>([])
  const temporizador = useRef<ReturnType<typeof setInterval> | null>(null)
  const contexto = useRef<AudioContext | null>(null)
  const cuadro = useRef<number | null>(null)
  const barras = useRef<(HTMLElement | null)[]>([])
  const reproductor = useRef<HTMLAudioElement>(null)

  const pararMedidor = useCallback(() => {
    if (cuadro.current !== null) cancelAnimationFrame(cuadro.current)
    cuadro.current = null
    void contexto.current?.close().catch(() => undefined)
    contexto.current = null
  }, [])

  const soltarMicrofono = useCallback(() => {
    flujo.current?.getTracks().forEach((t) => t.stop())
    flujo.current = null
    if (temporizador.current) clearInterval(temporizador.current)
    temporizador.current = null
    pararMedidor()
  }, [pararMedidor])

  const parar = useCallback(() => {
    const g = grabadora.current
    if (g && g.state !== 'inactive') g.stop()
  }, [])

  useEffect(
    () => () => {
      const g = grabadora.current
      if (g) {
        g.ondataavailable = null
        g.onstop = null
        if (g.state !== 'inactive') g.stop()
      }
      soltarMicrofono()
    },
    [soltarMicrofono],
  )

  useEffect(() => {
    if (!urlAudio) return
    return () => URL.revokeObjectURL(urlAudio)
  }, [urlAudio])

  /** Mueve las barras con el volumen. Sin Web Audio (o con movimiento reducido) quedan quietas. */
  function medirNivel(stream: MediaStream) {
    try {
      const reducido = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
      if (reducido || typeof AudioContext === 'undefined') return
      const ctx = new AudioContext()
      const analizador = ctx.createAnalyser()
      analizador.fftSize = 64
      ctx.createMediaStreamSource(stream).connect(analizador)
      contexto.current = ctx
      const datos = new Uint8Array(analizador.frequencyBinCount)
      const pintar = () => {
        analizador.getByteFrequencyData(datos)
        barras.current.forEach((b, i) => {
          if (!b) return
          const v = (datos[Math.min(datos.length - 1, i + 1)] ?? 0) / 255
          b.style.height = `${Math.max(10, Math.round(v * 100))}%`
        })
        cuadro.current = requestAnimationFrame(pintar)
      }
      pintar()
    } catch {
      /* el medidor es solo un adorno: la grabación sigue sin él */
    }
  }

  async function empezar() {
    setError(null)
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError({
        titulo: 'Grabación no disponible',
        mensaje: 'Tu navegador no permite grabar audio. Sube un archivo de audio en su lugar.',
      })
      return
    }
    setFase('pidiendo')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      flujo.current = stream
      const tipo = elegirTipo()
      const g = tipo ? new MediaRecorder(stream, { mimeType: tipo }) : new MediaRecorder(stream)
      trozos.current = []
      g.ondataavailable = (ev: BlobEvent) => {
        if (ev.data.size > 0) trozos.current.push(ev.data)
      }
      g.onstop = () => {
        const blob = new Blob(trozos.current, { type: g.mimeType || tipo || 'audio/webm' })
        trozos.current = []
        soltarMicrofono()
        grabadora.current = null
        if (blob.size === 0) {
          setError({ titulo: 'Grabación vacía', mensaje: 'La grabación quedó vacía. Prueba de nuevo.' })
          setFase('inactivo')
          return
        }
        setUrlAudio(URL.createObjectURL(blob))
        setReproduciendo(false)
        setFase('grabado')
        alGrabar(blob)
      }
      grabadora.current = g
      setSegundos(0)
      const inicio = Date.now()
      temporizador.current = setInterval(() => {
        const s = (Date.now() - inicio) / 1000
        setSegundos(s)
        setDuracion(Math.min(s, MAX_GRABACION_S))
        if (s >= MAX_GRABACION_S) parar()
      }, 250)
      g.start()
      setFase('grabando')
      medirNivel(stream)
    } catch (e) {
      soltarMicrofono()
      setError(errorDe(e))
      setFase('inactivo')
    }
  }

  function descartar() {
    if (reproductor.current && !reproductor.current.paused) reproductor.current.pause()
    setUrlAudio(null)
    setSegundos(0)
    setDuracion(0)
    setFase('inactivo')
    alDescartar()
  }

  async function regrabar() {
    descartar()
    await empezar()
  }

  function alternarReproduccion() {
    const a = reproductor.current
    if (!a) return
    if (a.paused) void a.play().catch(() => setReproduciendo(false))
    else a.pause()
  }

  const cercaDelLimite = segundos >= AVISO_GRABACION_S

  return (
    <div className="pila">
      <div className="grabador">
        {(fase === 'inactivo' || fase === 'pidiendo') && (
          <button
            type="button"
            className="boton-micro"
            aria-label={fase === 'pidiendo' ? 'Esperando permiso' : 'Grabar'}
            aria-disabled={fase === 'pidiendo' ? true : undefined}
            disabled={deshabilitado}
            onClick={() => {
              if (fase === 'inactivo') void empezar()
            }}
          >
            {fase === 'pidiendo' ? <span className="girador-grande" aria-hidden="true" /> : <Icono nombre="micro" />}
          </button>
        )}
        {fase === 'inactivo' && (
          <>
            <p className="tiempo-grab num">
              0:00 <small>/ {mmss(MAX_GRABACION_S)}</small>
            </p>
            <p className="peq suave">
              Pulsa para grabar. El navegador pedirá permiso del micrófono solo entonces.
            </p>
          </>
        )}
        {fase === 'pidiendo' && (
          <p role="status">
            <strong>Esperando el permiso del micrófono…</strong>
            <br />
            <span className="peq suave">Pulsa «Permitir» en el aviso del navegador.</span>
          </p>
        )}
        {fase === 'grabando' && (
          <>
            <button type="button" className="boton-micro grabando" aria-label="Detener" onClick={parar}>
              <Icono nombre="detener" relleno />
            </button>
            <div className="ondas" aria-hidden="true">
              {Array.from({ length: BARRAS_NIVEL }, (_, i) => (
                <i
                  key={i}
                  ref={(el) => {
                    barras.current[i] = el
                  }}
                  style={{ height: '18%' }}
                />
              ))}
            </div>
            <p className={`tiempo-grab num${cercaDelLimite ? ' tiempo-aviso' : ''}`} role="timer" aria-live="off">
              {mmss(segundos)} <small>/ {mmss(MAX_GRABACION_S)}</small>
            </p>
            <div className="barra-tiempo" aria-hidden="true">
              <span
                style={{
                  width: `${Math.min(100, (segundos / MAX_GRABACION_S) * 100)}%`,
                  background: cercaDelLimite ? 'var(--color-aviso-borde)' : undefined,
                }}
              />
            </div>
            <p role="status" className="peq">
              Grabando… pulsa el botón para detener. Se detiene sola a los {mmss(MAX_GRABACION_S)}.
            </p>
          </>
        )}
        {fase === 'grabado' && urlAudio && (
          <>
            <div className="reproductor" role="group" aria-label="Tu grabación">
              <button
                type="button"
                className="boton boton-icono reproducir"
                aria-label={reproduciendo ? 'Pausar tu grabación' : 'Reproducir tu grabación'}
                onClick={alternarReproduccion}
              >
                <Icono nombre={reproduciendo ? 'pausa' : 'jugar'} relleno={!reproduciendo} />
              </button>
              <span className="onda-estatica" aria-hidden="true">
                {ONDA_ESTATICA.map((h, i) => (
                  <i key={i} style={{ height: `${h}%` }} />
                ))}
              </span>
              <span className="num peq">{mmss(duracion)}</span>
              <audio
                ref={reproductor}
                src={urlAudio}
                preload="metadata"
                hidden
                onPlay={() => setReproduciendo(true)}
                onPause={() => setReproduciendo(false)}
                onEnded={() => setReproduciendo(false)}
              />
            </div>
            <div className="fila">
              <button
                type="button"
                className="boton boton-fantasma boton-peq"
                aria-label="Descartar grabación"
                onClick={descartar}
                disabled={deshabilitado}
              >
                <Icono nombre="papelera" />
                Descartar
              </button>
              <button
                type="button"
                className="boton boton-fantasma boton-peq"
                onClick={() => void regrabar()}
                disabled={deshabilitado}
              >
                <Icono nombre="micro" />
                Grabar de nuevo
              </button>
            </div>
          </>
        )}
        {error && (
          <div className="alerta-ancho">
            <Alerta titulo={error.titulo} icono="candado">
              {error.mensaje}
            </Alerta>
          </div>
        )}
      </div>
      {alternativa && fase === 'inactivo' && (
        <>
          <div className="separador">o</div>
          {alternativa}
        </>
      )}
    </div>
  )
}
