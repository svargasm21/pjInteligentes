import type { components } from '../api/esquema'
import { decimal, mmss } from '../formato'

type Fluidez = components['schemas']['MedidasFluidez']

/** Cuatro mosaicos de fluidez. Sin valores «buenos/malos»: no están validados. */
export function FluidezVista({
  fluidez,
  duracionAudio,
  muletillas,
}: {
  fluidez: Fluidez
  duracionAudio?: number | null
  /** Muletillas detectadas (texto), si se conocen. */
  muletillas: string[]
}) {
  return (
    <section className="pila-s" aria-labelledby="titulo-fluidez">
      <h3 className="peq" id="titulo-fluidez">
        Fluidez
      </h3>
      <div className="metricas">
        <div className="metrica">
          <span className="valor num">{decimal(fluidez.palabras_por_minuto, 0)}</span>
          <span className="nombre">Palabras por minuto</span>
          <span className="nota">mientras hablas</span>
        </div>
        <div className="metrica">
          <span className="valor num">
            {decimal(fluidez.tiempo_habla_s)} <small>s</small>
          </span>
          <span className="nombre">Tiempo de habla</span>
          {duracionAudio != null && duracionAudio > 0 && (
            <span className="nota">de {mmss(duracionAudio)} de audio</span>
          )}
        </div>
        <div className="metrica">
          <span className="valor num">{fluidez.pausas_largas}</span>
          <span className="nombre">Pausas largas</span>
          <span className="nota">
            {decimal(fluidez.pausas_largas_por_minuto)} por minuto · media {decimal(fluidez.pausa_media_s, 2)} s ·
            más de {decimal(fluidez.umbral_pausa_s)} s
          </span>
        </div>
        <div className="metrica">
          <span className="valor num">{fluidez.muletillas}</span>
          <span className="nombre">Muletillas</span>
          {muletillas.length > 0 && <span className="nota">{muletillas.join(', ')}</span>}
        </div>
      </div>
    </section>
  )
}
