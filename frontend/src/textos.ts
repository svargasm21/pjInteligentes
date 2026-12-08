import type { Nivel } from './api/tipos'

const NOMBRE_IDIOMA: Record<string, string> = {
  en: 'inglés',
  es: 'español',
  de: 'alemán',
  fr: 'francés',
  pt: 'portugués',
  it: 'italiano',
}

/** "es" → "español" (o el código si no se conoce). */
export function nombreIdioma(codigo: string): string {
  return NOMBRE_IDIOMA[codigo] ?? codigo
}

export function capitalizar(texto: string): string {
  return texto.charAt(0).toLocaleUpperCase('es') + texto.slice(1)
}

/** ["a", "b", "c"] → "a, b y c" (con "e" delante de palabras que empiezan por i o hi). */
export function unirLista(items: string[]): string {
  if (items.length <= 1) return items.join('')
  const ultimo = items[items.length - 1] ?? ''
  const conjuncion = /^h?i(?!e)/i.test(ultimo) ? 'e' : 'y'
  return `${items.slice(0, -1).join(', ')} ${conjuncion} ${ultimo}`
}

/** Nombres del MCER en español, para el título del nivel estimado. */
export const NOMBRE_NIVEL: Record<Nivel, string> = {
  A1: 'Acceso',
  A2: 'Plataforma',
  B1: 'Umbral',
  B2: 'Avanzado',
  C1: 'Dominio operativo eficaz',
  C2: 'Maestría',
}

/** Palabras que lee el modelo como máximo (aprox.). */
export const PALABRAS_MODELO = 380
/** Por debajo de este número de palabras el modelo avisa de que el resultado es poco fiable. */
export const PALABRAS_MINIMAS = 50

export function contarPalabras(texto: string): number {
  const t = texto.trim()
  return t === '' ? 0 : t.split(/\s+/).length
}
