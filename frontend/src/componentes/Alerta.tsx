import type { ReactNode } from 'react'
import { Icono } from './Icono'
import type { NombreIcono } from './Icono'

export type TipoAlerta = 'error' | 'aviso' | 'info' | 'exito'

const ICONO: Record<TipoAlerta, NombreIcono> = {
  error: 'alerta',
  aviso: 'alerta',
  info: 'chispa',
  exito: 'check',
}

/**
 * Alerta con icono + texto (nunca solo color). Los errores usan `role="alert"`; el resto, `status`.
 * El cuerpo va como texto directo del bloque y las acciones (botones) debajo.
 */
export function Alerta({
  children,
  tipo = 'error',
  titulo,
  icono,
  acciones,
  id,
}: {
  children?: ReactNode
  tipo?: TipoAlerta
  titulo?: string
  icono?: NombreIcono
  acciones?: ReactNode
  id?: string
}) {
  return (
    <div id={id} className={`alerta alerta-${tipo}`} role={tipo === 'error' ? 'alert' : 'status'}>
      <Icono nombre={icono ?? ICONO[tipo]} />
      <div>
        {titulo && <strong>{titulo}</strong>}
        {children}
        {acciones && <div className="acciones acciones-fila">{acciones}</div>}
      </div>
    </div>
  )
}
