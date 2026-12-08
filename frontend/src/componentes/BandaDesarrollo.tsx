import { Icono } from './Icono'

export const MODELO_DESARROLLO = 'ejemplos-desarrollo'

/** Banda de «Modo desarrollo»: los ejercicios son de ejemplo, no los generó el modelo de lenguaje. */
export function BandaDesarrollo({ texto }: { texto: string }) {
  return (
    <div className="banda-desarrollo" role="note">
      <Icono nombre="llave" grande />
      <div>
        <strong>Modo desarrollo: ejercicios de ejemplo</strong>
        {texto} Modelo: <code>{MODELO_DESARROLLO}</code>.
      </div>
    </div>
  )
}
