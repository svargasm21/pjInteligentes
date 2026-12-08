import { act, renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { api } from '../api/cliente'
import { trabajoListoPractica } from '../pruebas/datos'
import { errorApi, servidor } from '../pruebas/servidor'
import { useTrabajo } from './useTrabajo'

const crear = () => api.practica(['preposiciones'], 'B1', 'personalizado')

function contarSondeos(respuesta: () => Response) {
  const cuenta = { n: 0 }
  servidor.use(
    http.get('/api/trabajos/:id', () => {
      cuenta.n += 1
      return respuesta()
    }),
  )
  return cuenta
}

describe('useTrabajo', () => {
  it('sondea hasta listo y se detiene', async () => {
    let llamadas = 0
    const cuenta = contarSondeos(() => {
      llamadas += 1
      return llamadas < 3
        ? HttpResponse.json({ id: 'trabajo-1', tipo: 'practica', estado: 'procesando', segundos: 1, progreso: 'Ronda 1' })
        : HttpResponse.json(trabajoListoPractica())
    })
    const { result } = renderHook(() => useTrabajo({ tipo: 'practica', intervaloMs: 10 }))
    await act(() => result.current.iniciar(crear))
    await waitFor(() => expect(result.current.fase).toBe('listo'))
    expect(result.current.estado?.practica?.ejercicios).toHaveLength(2)
    expect(cuenta.n).toBe(3)
    await new Promise((r) => setTimeout(r, 80))
    expect(cuenta.n).toBe(3)
  })

  it('se detiene en error y expone error.mensaje', async () => {
    const cuenta = contarSondeos(() =>
      HttpResponse.json({
        id: 'trabajo-1',
        tipo: 'practica',
        estado: 'error',
        segundos: 2,
        error: { codigo: 'tiempo_agotado', mensaje: 'El motor tardó demasiado en responder.' },
      }),
    )
    const { result } = renderHook(() => useTrabajo({ tipo: 'practica', intervaloMs: 10 }))
    await act(() => result.current.iniciar(crear))
    await waitFor(() => expect(result.current.fase).toBe('error'))
    expect(result.current.error?.mensaje).toBe('El motor tardó demasiado en responder.')
    await new Promise((r) => setTimeout(r, 80))
    expect(cuenta.n).toBe(1)
  })

  it('un 404 corta de inmediato con el mensaje del servidor', async () => {
    contarSondeos(() => errorApi(404, 'trabajo_no_encontrado', 'No encontré ese análisis.'))
    const { result } = renderHook(() => useTrabajo({ tipo: 'voz', intervaloMs: 10 }))
    await act(() => result.current.iniciar(crear))
    await waitFor(() => expect(result.current.fase).toBe('error'))
    expect(result.current.error).toEqual({ codigo: 'trabajo_no_encontrado', mensaje: 'No encontré ese análisis.' })
  })

  it('tolera fallos sueltos y se rinde tras 3 seguidos', async () => {
    const cuenta = contarSondeos(() => errorApi(503, 'motor_ocupado', 'El motor está atendiendo a otras personas.'))
    const { result } = renderHook(() => useTrabajo({ tipo: 'practica', intervaloMs: 10 }))
    await act(() => result.current.iniciar(crear))
    await waitFor(() => expect(result.current.fase).toBe('error'))
    expect(cuenta.n).toBe(3)
    expect(result.current.error?.mensaje).toBe('El motor está atendiendo a otras personas.')
  })

  it('termina con un error al agotar el plazo total', async () => {
    contarSondeos(() => HttpResponse.json({ id: 'trabajo-1', tipo: 'practica', estado: 'en_cola', posicion: 2, segundos: 0 }))
    const { result } = renderHook(() => useTrabajo({ tipo: 'practica', intervaloMs: 10, plazoTotalS: 0.05 }))
    await act(() => result.current.iniciar(crear))
    await waitFor(() => expect(result.current.fase).toBe('error'))
    expect(result.current.error?.codigo).toBe('tiempo_agotado')
  })

  it('si falla la creación pasa a error y avisa', async () => {
    servidor.use(http.post('/api/practica', () => errorApi(409, 'trabajo_en_curso', 'Ya tienes un análisis en curso.')))
    let status = 0
    const { result } = renderHook(() =>
      useTrabajo({ tipo: 'practica', intervaloMs: 10, alFallarCreacion: (e) => (status = e.status) }),
    )
    await act(() => result.current.iniciar(crear))
    expect(result.current.fase).toBe('error')
    expect(result.current.error?.mensaje).toBe('Ya tienes un análisis en curso.')
    expect(status).toBe(409)
  })

  it('reiniciar cancela el sondeo', async () => {
    const cuenta = contarSondeos(() => HttpResponse.json({ id: 'trabajo-1', tipo: 'practica', estado: 'procesando', segundos: 0 }))
    const { result } = renderHook(() => useTrabajo({ tipo: 'practica', intervaloMs: 10 }))
    await act(() => result.current.iniciar(crear))
    await waitFor(() => expect(cuenta.n).toBeGreaterThan(0))
    act(() => result.current.reiniciar())
    const n = cuenta.n
    await new Promise((r) => setTimeout(r, 80))
    expect(cuenta.n).toBeLessThanOrEqual(n + 1)
    expect(result.current.fase).toBe('reposo')
  })
})
