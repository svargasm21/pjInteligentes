import { useSalud, motivoNoDisponible } from '../hooks/useSalud'
import type { Funcion } from '../hooks/useSalud'
import { useTiempoEncendiendo } from '../hooks/useTiempoEncendiendo'
import { mmss } from '../formato'
import { Icono } from './Icono'

/**
 * Motivo por el que un botón está deshabilitado (RF-13), enlazable con `aria-describedby`.
 * Con el motor apagado ofrece «Encender ahora» sin salir de la pantalla.
 */
export function MotivoMotor({ id, funcion }: { id: string; funcion: Funcion }) {
  const { salud, errorSalud, encender, encendiendoAhora } = useSalud()
  const tiempo = useTiempoEncendiendo()
  const motivo = motivoNoDisponible(salud, errorSalud, funcion)
  if (motivo === null) return null
  const puedeEncender = salud?.motor === 'apagado' && salud.puede_encender
  const icono = salud?.motor === 'apagado' ? 'rayo' : 'reloj'
  return (
    <div className="motivo">
      <Icono nombre={icono} />
      <div id={id}>
        {motivo}{' '}
        {puedeEncender && (
          <button
            type="button"
            className="enlace-boton"
            onClick={() => {
              if (!encendiendoAhora) void encender()
            }}
            aria-disabled={encendiendoAhora}
          >
            {encendiendoAhora ? 'Encendiendo…' : 'Encender ahora'}
          </button>
        )}
        {tiempo !== null && <span className="num">· {mmss(tiempo)}</span>}
      </div>
    </div>
  )
}
