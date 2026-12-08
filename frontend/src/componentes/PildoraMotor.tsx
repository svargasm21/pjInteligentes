import { useSalud } from '../hooks/useSalud'
import { useTiempoEncendiendo } from '../hooks/useTiempoEncendiendo'
import { mmss } from '../formato'

/** Estado del motor siempre visible en la cabecera: punto + texto, nunca solo color. Lleva a Inicio. */
export function PildoraMotor({ alAbrir }: { alAbrir: () => void }) {
  const { salud, errorSalud } = useSalud()
  const tiempo = useTiempoEncendiendo()

  let punto = 'punto'
  let largo = 'Comprobando…'
  let corto = '…'
  if (salud?.motor === 'listo') {
    punto = 'punto punto-listo'
    largo = 'Motor de IA listo'
    corto = 'Listo'
  } else if (salud?.motor === 'encendiendo') {
    punto = 'punto punto-encendiendo'
    largo = tiempo !== null ? `Encendiendo · ${mmss(tiempo)}` : 'Encendiendo…'
    corto = tiempo !== null ? mmss(tiempo) : '…'
  } else if (salud?.motor === 'apagado') {
    punto = 'punto punto-apagado'
    largo = salud.puede_encender ? 'Motor de IA apagado' : 'Motor de IA no disponible'
    corto = salud.puede_encender ? 'Apagado' : 'No disponible'
  } else if (errorSalud) {
    punto = 'punto punto-error'
    largo = 'Sin estado del motor'
    corto = 'Sin estado'
  }

  return (
    <button type="button" className="motor-pildora" onClick={alAbrir}>
      <span className={punto} aria-hidden="true" />
      <span className="texto-largo">{largo}</span>
      <span className="texto-corto">{corto}</span>
    </button>
  )
}
