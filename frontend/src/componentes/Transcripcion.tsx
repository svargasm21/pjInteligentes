import { Fragment } from 'react'
import type { components } from '../api/esquema'

type Palabra = components['schemas']['Palabra']

const normalizar = (t: string) => t.toLowerCase().replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '')

/** Muletillas detectadas (sin repetir), en el orden en que aparecen. */
export function muletillasDe(palabras: Palabra[]): string[] {
  const vistas = new Set<string>()
  for (const p of palabras) {
    const n = normalizar(p.texto)
    if (p.es_muletilla && n) vistas.add(n)
  }
  return [...vistas]
}

/**
 * Alinea el texto con la lista de palabras de Whisper (en orden) para saber qué palabras del texto
 * son muletillas. Si una palabra no aparece cerca, se deja sin marcar.
 */
function trocear(texto: string, palabras: Palabra[]): { texto: string; muletilla: boolean }[] {
  const partes = texto.split(/(\s+)/)
  let j = 0
  return partes.map((parte) => {
    const n = normalizar(parte)
    if (!n) return { texto: parte, muletilla: false }
    for (let k = j; k < Math.min(palabras.length, j + 4); k++) {
      const p = palabras[k]
      if (p && normalizar(p.texto) === n) {
        j = k + 1
        return { texto: parte, muletilla: p.es_muletilla }
      }
    }
    return { texto: parte, muletilla: false }
  })
}

/** Transcripción legible con las muletillas resaltadas (fondo + subrayado ondulado, no solo color). */
export function Transcripcion({ texto, palabras, idioma }: { texto: string; palabras: Palabra[]; idioma?: string }) {
  const hay = palabras.some((p) => p.es_muletilla)
  return (
    <div className="pila-s">
      <h3 className="peq">Transcripción</h3>
      {texto.trim() ? (
        <p className="transcripcion" lang={idioma}>
          {hay
            ? trocear(texto, palabras).map((p, i) =>
                p.muletilla ? (
                  <mark key={i} className="muletilla">
                    {p.texto}
                  </mark>
                ) : (
                  <Fragment key={i}>{p.texto}</Fragment>
                ),
              )
            : texto}
        </p>
      ) : (
        <p className="sin-habla">
          <svg className="icono" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <path d="M3 12h2M7 8v8M11 5v14M15 9v6M19 11v2" />
          </svg>
          No se reconoció habla en el audio.
        </p>
      )}
      {hay && (
        <p className="peq suave">
          <mark className="muletilla">resaltado</mark> = muletilla detectada
        </p>
      )}
    </div>
  )
}
