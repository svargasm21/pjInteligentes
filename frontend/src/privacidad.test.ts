import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

function archivos(dir: string): string[] {
  return readdirSync(dir).flatMap((n) => {
    const ruta = join(dir, n)
    return statSync(ruta).isDirectory() ? archivos(ruta) : [ruta]
  })
}

const fuentes = archivos('src').filter(
  (f) => /\.(ts|tsx|css)$/.test(f) && !/\.test\.|[\\/]pruebas[\\/]|esquema\.ts$/.test(f),
)

describe('privacidad del código fuente', () => {
  it('hay fuentes que revisar', () => {
    expect(fuentes.length).toBeGreaterThan(10)
  })

  it('no usa almacenamiento del navegador (RNF-04)', () => {
    for (const f of fuentes) {
      const t = readFileSync(f, 'utf8')
      expect(t, f).not.toMatch(/localStorage|sessionStorage|indexedDB|document\.cookie/)
    }
  })

  it('no incluye URLs externas, ni la del motor, ni secretos', () => {
    for (const f of fuentes) {
      const t = readFileSync(f, 'utf8')
      expect(t, f).not.toMatch(/https?:\/\/(?!localhost|127\.0\.0\.1)/)
      expect(t, f).not.toMatch(/modal\.run|GAPWISE_|X-Gapwise-Secreto/i)
    }
  })
})
