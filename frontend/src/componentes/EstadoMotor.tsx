import { INTERVALO_SALUD_MS, useSalud } from '../hooks/useSalud'
import { useAhora } from '../hooks/useAhora'
import { useTiempoEncendiendo } from '../hooks/useTiempoEncendiendo'
import { mmss } from '../formato'
import { nombreIdioma, unirLista } from '../textos'
import { Alerta } from './Alerta'
import { Icono } from './Icono'

/** Duración de referencia del arranque en frío (1–2 min); fija en el cliente, no la mide el servidor. */
export const ARRANQUE_ESTIMADO_S = 120

const PASOS = [
  'Solicitud enviada a la GPU',
  'Cargando los modelos (clasificador, Whisper y Qwen3)',
  'Listo para analizar',
] as const

/** Tarjeta del motor de IA (Inicio): comprobando, apagado, encendiendo, listo, no disponible y error. */
export function EstadoMotor() {
  const { salud, errorSalud, recibidoEn, encender, encendiendoAhora, errorEncender, refrescar } = useSalud()
  const tiempo = useTiempoEncendiendo()
  const listo = salud?.motor === 'listo'
  const ahora = useAhora(listo)

  let cuerpo
  let estado: 'listo' | 'encendiendo' | 'apagado' | 'otro' = 'otro'

  if (!salud && errorSalud) {
    cuerpo = (
      <Alerta
        titulo="No pude comprobar el estado del motor"
        acciones={
          <button type="button" className="boton boton-secundario boton-peq" onClick={() => void refrescar()}>
            <Icono nombre="repetir" />
            Reintentar
          </button>
        }
      >
        {errorSalud}
      </Alerta>
    )
  } else if (!salud) {
    cuerpo = (
      <div className="pila" aria-busy="true">
        <div className="motor-cabeza">
          <span className="burbuja esqueleto" style={{ width: 56, height: 56, borderRadius: 18 }} />
          <div className="pila-s" style={{ flex: 1 }} aria-hidden="true">
            <span className="esqueleto esq-linea" style={{ width: '55%', height: 22 }} />
            <span className="esqueleto esq-linea" style={{ width: '85%' }} />
          </div>
        </div>
        <p role="status" className="peq suave">
          Comprobando el estado del motor de IA…
        </p>
      </div>
    )
  } else if (salud.motor === 'encendiendo') {
    estado = 'encendiendo'
    const t = tiempo ?? 0
    const pct = Math.min(95, (t / ARRANQUE_ESTIMADO_S) * 100)
    const lento = t >= ARRANQUE_ESTIMADO_S
    const restante = Math.max(0, ARRANQUE_ESTIMADO_S - t)
    cuerpo = (
      <div className="pila">
        <div className="motor-cabeza">
          <span className="burbuja">
            <Icono nombre="rayo" grande />
          </span>
          <div className="pila-s">
            <p className="motor-estado">
              <span className="punto punto-encendiendo" aria-hidden="true" />
              Encendiendo el motor de IA
            </p>
            <p className="suave">
              {salud.mensaje} Puedes seguir usando la app; te avisamos cuando esté listo.
            </p>
          </div>
          {tiempo !== null && (
            <p className="cronometro" role="timer" aria-live="off" aria-label={`Tiempo transcurrido ${mmss(tiempo)}`}>
              {mmss(tiempo)}
            </p>
          )}
        </div>
        <div
          className="progreso"
          role="progressbar"
          aria-label="Arranque del motor (estimado)"
          aria-valuemin={0}
          aria-valuemax={ARRANQUE_ESTIMADO_S}
          aria-valuenow={Math.min(ARRANQUE_ESTIMADO_S, Math.floor(t))}
          aria-valuetext={`${Math.floor(t)} segundos de unos ${ARRANQUE_ESTIMADO_S}`}
        >
          <span style={{ width: `${pct}%` }} />
        </div>
        <div className="fila entre peq suave">
          <span>
            {lento
              ? 'Está tardando más de lo habitual; sigue encendiendo.'
              : 'Estimado a partir de 1–2 minutos'}
          </span>
          {!lento && tiempo !== null && <span className="num">~{mmss(restante)} restante</span>}
        </div>
        <ol className="pasos" aria-label="Qué está pasando">
          {PASOS.map((p, i) => {
            const clase = i === 0 ? 'hecho' : i === 1 ? 'actual' : ''
            return (
              <li key={p} className={clase}>
                <span className="marca-paso" aria-hidden="true">
                  {i === 0 && <Icono nombre="check" />}
                </span>
                {p}
              </li>
            )
          })}
        </ol>
      </div>
    )
  } else if (salud.motor === 'listo') {
    estado = 'listo'
    const idiomas = unirLista(salud.idiomas_nivel.map(nombreIdioma))
    const todo = Object.values(salud.funciones).every(Boolean)
    const hace = Math.max(0, Math.round((ahora - recibidoEn) / 1000))
    cuerpo = (
      <div className="pila">
        <div className="motor-cabeza">
          <span className="burbuja">
            <Icono nombre="check" grande />
          </span>
          <div className="pila-s">
            <p className="motor-estado">
              <span className="punto punto-listo" aria-hidden="true" />
              Motor de IA listo
            </p>
            <p className="suave">
              {todo ? 'Todo funciona: texto, voz y práctica.' : salud.mensaje}
              {idiomas && (
                <>
                  {' '}
                  Estima el nivel en <strong>{idiomas}</strong>.
                </>
              )}
            </p>
          </div>
        </div>
        {recibidoEn > 0 && (
          <p className="peq suave">
            Comprobado hace {hace} s · se actualiza cada {INTERVALO_SALUD_MS / 1000} s
          </p>
        )}
      </div>
    )
  } else {
    estado = 'apagado'
    const puede = salud.puede_encender
    cuerpo = (
      <div className="pila">
        <div className="motor-cabeza">
          <span className="burbuja">
            <Icono nombre="rayo" grande />
          </span>
          <div className="pila-s">
            <p className="motor-estado">
              <span className="punto punto-apagado" aria-hidden="true" />
              {puede ? 'Motor de IA apagado' : 'Motor de IA no disponible'}
            </p>
            <p className="suave">{salud.mensaje}</p>
          </div>
        </div>
        {puede ? (
          <div className="fila entre">
            <p className="peq suave">
              Mientras tanto puedes leer «Acerca de», elegir temas para practicar y escribir tu texto.
            </p>
            <button
              type="button"
              className="boton"
              onClick={() => {
                if (!encendiendoAhora) void encender()
              }}
              aria-disabled={encendiendoAhora}
            >
              {encendiendoAhora ? (
                <>
                  <span className="girador" aria-hidden="true" />
                  Encendiendo…
                </>
              ) : (
                <>
                  <Icono nombre="rayo" />
                  Encender motor de IA
                </>
              )}
            </button>
          </div>
        ) : (
          <p className="peq suave">
            Puedes explorar la app; los análisis y la práctica se activarán cuando el equipo conecte el motor.
          </p>
        )}
      </div>
    )
  }

  return (
    <section
      id="motor"
      className="tarjeta tarjeta-protagonista motor"
      data-motor={estado}
      aria-labelledby="motor-titulo"
      aria-live="polite"
    >
      <h2 id="motor-titulo" className="solo-lector">
        Estado del motor de IA
      </h2>
      {cuerpo}
      {errorEncender && <Alerta titulo="No pude encender el motor">{errorEncender}</Alerta>}
      {salud && errorSalud && <p className="peq suave">No pude actualizar el estado: {errorSalud}</p>}
    </section>
  )
}
