import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { errorApi, servidor } from '../pruebas/servidor'
import { alPerderSesion, api, ErrorCliente } from './cliente'

async function capturar(p: Promise<unknown>): Promise<ErrorCliente> {
  try {
    await p
  } catch (e) {
    return e as ErrorCliente
  }
  throw new Error('se esperaba un error')
}

describe('cliente de la API', () => {
  it('devuelve los datos tipados', async () => {
    const idiomas = await api.idiomas()
    expect(idiomas).toHaveLength(6)
  })

  it('traduce un error de la API a ErrorCliente con su mensaje', async () => {
    servidor.use(http.post('/api/nivel', () => errorApi(422, 'entrada_invalida', 'Escribe un texto.')))
    const e = await capturar(api.nivel('', 'auto'))
    expect(e).toMatchObject({ status: 422, codigo: 'entrada_invalida', message: 'Escribe un texto.' })
  })

  it('usa un mensaje en español si el cuerpo no es un ErrorApi', async () => {
    servidor.use(http.get('/api/salud', () => new HttpResponse('<html>boom</html>', { status: 502 })))
    const e = await capturar(api.salud())
    expect(e.status).toBe(502)
    expect(e.message).toBe('El motor de IA respondió con un error. Prueba de nuevo.')
  })

  it('lee Retry-After en un 429', async () => {
    servidor.use(
      http.post('/api/acceso', () =>
        errorApi(429, 'demasiados_intentos', 'Demasiados intentos. Prueba de nuevo en 10 minutos.', {
          'Retry-After': '600',
        }),
      ),
    )
    const e = await capturar(api.acceso('x'))
    expect(e.status).toBe(429)
    expect(e.reintentarEn).toBe(600)
  })

  it('un fallo de red da un mensaje en español', async () => {
    servidor.use(http.get('/api/idiomas', () => HttpResponse.error()))
    const e = await capturar(api.idiomas())
    expect(e.codigo).toBe('red')
    expect(e.message).toMatch(/No pude conectar/)
  })

  it('un 401 sin_sesion avisa a los oyentes; un 401 codigo_invalido no', async () => {
    const oyente = vi.fn()
    const quitar = alPerderSesion(oyente)
    servidor.use(http.get('/api/salud', () => errorApi(401, 'sin_sesion', 'Tu sesión caducó.')))
    await capturar(api.salud())
    expect(oyente).toHaveBeenCalledTimes(1)
    servidor.use(http.post('/api/acceso', () => errorApi(401, 'codigo_invalido', 'No es correcto.')))
    await capturar(api.acceso('mal'))
    expect(oyente).toHaveBeenCalledTimes(1)
    quitar()
  })

  it('acceso y salir aceptan 204 sin cuerpo', async () => {
    await expect(api.acceso('bien')).resolves.toBeUndefined()
    await expect(api.salir()).resolves.toBeUndefined()
  })

  it('voz envía el Blob binario con su tipo base, sin parámetros de códec', async () => {
    let tipo: string | null = null
    let tam = 0
    servidor.use(
      http.post('/api/voz', async ({ request }) => {
        tipo = request.headers.get('content-type')
        tam = (await request.arrayBuffer()).byteLength
        return HttpResponse.json({ id: 'x', tipo: 'voz', estado: 'en_cola', posicion: 0 }, { status: 202 })
      }),
    )
    const creado = await api.voz(new Blob([new Uint8Array(321)], { type: 'audio/webm;codecs=opus' }), 'auto', false)
    expect(creado.id).toBe('x')
    expect(tipo).toBe('audio/webm')
    expect(tam).toBe(321)
  })
})
