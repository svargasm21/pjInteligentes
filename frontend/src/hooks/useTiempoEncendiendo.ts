import { useAhora } from './useAhora'
import { useSalud } from './useSalud'

/**
 * Segundos que lleva encendiéndose el motor (el de la pasarela más lo transcurrido desde que llegó el
 * dato), o `null` si no se está encendiendo o la pasarela no da el tiempo.
 */
export function useTiempoEncendiendo(): number | null {
  const { salud, recibidoEn } = useSalud()
  const encendiendo = salud?.motor === 'encendiendo'
  const ahora = useAhora(encendiendo)
  if (!encendiendo || salud.encendiendo_desde_s == null) return null
  return salud.encendiendo_desde_s + Math.max(0, (ahora - recibidoEn) / 1000)
}
