import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import {
  DEBILIDADES,
  EJEMPLOS,
  IDIOMAS,
  NIVEL_B1,
  SALUD_LISTO,
  trabajoListoPractica,
} from './datos'

export const errorApi = (status: number, codigo: string, mensaje: string, cabeceras?: HeadersInit) =>
  HttpResponse.json({ codigo, mensaje }, { status, headers: cabeceras })

/** Manejadores por defecto: sesión activa y motor listo. Cada prueba los sustituye con `servidor.use`. */
export const manejadores = [
  http.get('/api/sesion', () => HttpResponse.json({ activa: true, expira: null })),
  http.post('/api/acceso', () => new HttpResponse(null, { status: 204 })),
  http.post('/api/salir', () => new HttpResponse(null, { status: 204 })),
  http.get('/api/salud', () => HttpResponse.json(SALUD_LISTO)),
  http.post('/api/motor/encender', () => HttpResponse.json(SALUD_LISTO)),
  http.get('/api/idiomas', () => HttpResponse.json(IDIOMAS)),
  http.get('/api/debilidades', () => HttpResponse.json(DEBILIDADES)),
  http.get('/api/ejemplos', () => HttpResponse.json(EJEMPLOS)),
  http.post('/api/nivel', () => HttpResponse.json(NIVEL_B1)),
  http.post('/api/practica', () =>
    HttpResponse.json({ id: 'trabajo-1', tipo: 'practica', estado: 'en_cola', posicion: 0 }, { status: 202 }),
  ),
  http.get('/api/trabajos/:id', ({ params }) => HttpResponse.json(trabajoListoPractica(String(params.id)))),
  http.post('/api/calificar', () =>
    HttpResponse.json({ correcta: true, retroalimentacion_es: '¡Muy bien!', respuesta_esperada: 'in' }),
  ),
]

export const servidor = setupServer(...manejadores)
