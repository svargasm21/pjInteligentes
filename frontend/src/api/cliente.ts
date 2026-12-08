import createClient from 'openapi-fetch'
import type { paths } from './esquema'
import type {
  CategoriaInfo,
  Ejercicio,
  EstadoServicio,
  EstadoSesion,
  EstadoTrabajo,
  IdiomaInfo,
  ModoPractica,
  Nivel,
  CodigoIdioma,
  Categoria,
  Resultado,
  ResultadoNivel,
  TextoEjemplo,
  TrabajoCreado,
} from './tipos'

/** Error de la API con mensaje en español listo para mostrar. */
export class ErrorCliente extends Error {
  readonly status: number
  readonly codigo: string
  readonly reintentarEn: number | null

  constructor(status: number, codigo: string, mensaje: string, reintentarEn: number | null = null) {
    super(mensaje)
    this.name = 'ErrorCliente'
    this.status = status
    this.codigo = codigo
    this.reintentarEn = reintentarEn
  }
}

// Plazos del navegador (api.md §1).
export const PLAZO_MS = { texto: 30_000, voz: 60_000, corto: 10_000 } as const

const MENSAJES_POR_ESTADO: Record<number, string> = {
  401: 'Tu sesión no es válida o caducó. Escribe el código de acceso.',
  403: 'Petición rechazada por seguridad.',
  404: 'No encontré lo que buscabas.',
  409: 'Ya tienes un análisis en curso. Espera a que termine.',
  413: 'El archivo es demasiado grande.',
  415: 'Formato de audio no admitido. Usa webm, ogg, mp4, mp3 o wav.',
  422: 'Revisa los datos enviados.',
  429: 'Demasiados intentos. Prueba de nuevo más tarde.',
  502: 'El motor de IA respondió con un error. Prueba de nuevo.',
  503: 'El motor de IA no está disponible ahora.',
  504: 'El motor tardó demasiado en responder.',
}

type Oyente = () => void
const oyentesSinSesion = new Set<Oyente>()

/** Avisa cuando cualquier llamada recibe 401 `sin_sesion` (lleva a la pantalla del código). */
export function alPerderSesion(oyente: Oyente): () => void {
  oyentesSinSesion.add(oyente)
  return () => {
    oyentesSinSesion.delete(oyente)
  }
}

const cliente = createClient<paths>({
  baseUrl: globalThis.location.origin,
  // Se resuelve en cada llamada para que las pruebas puedan interceptar fetch.
  fetch: (peticion) => globalThis.fetch(peticion),
})

function conPlazo(ms: number): { signal: AbortSignal; limpiar: () => void } {
  const control = new AbortController()
  const id = setTimeout(() => control.abort(), ms)
  return { signal: control.signal, limpiar: () => clearTimeout(id) }
}

interface Respuesta<T> {
  data?: T
  error?: unknown
  response: Response
}

function aErrorCliente(resp: Response, cuerpo: unknown): ErrorCliente {
  let codigo = 'error'
  let mensaje = MENSAJES_POR_ESTADO[resp.status] ?? 'Algo salió mal. Prueba de nuevo.'
  if (cuerpo && typeof cuerpo === 'object') {
    const c = cuerpo as Record<string, unknown>
    if (typeof c.codigo === 'string') codigo = c.codigo
    if (typeof c.mensaje === 'string' && c.mensaje) mensaje = c.mensaje
  }
  const ra = Number(resp.headers.get('Retry-After'))
  return new ErrorCliente(resp.status, codigo, mensaje, Number.isFinite(ra) && ra > 0 ? ra : null)
}

async function ejecutar<T>(
  ms: number,
  llamada: (signal: AbortSignal) => Promise<Respuesta<T>>,
): Promise<T> {
  const { signal, limpiar } = conPlazo(ms)
  let r: Respuesta<T>
  try {
    r = await llamada(signal)
  } catch (e) {
    if (e instanceof ErrorCliente) throw e
    if (signal.aborted) {
      throw new ErrorCliente(0, 'tiempo_agotado', 'La respuesta tardó demasiado. Prueba de nuevo.')
    }
    throw new ErrorCliente(
      0,
      'red',
      'No pude conectar con el servidor. Revisa tu conexión e inténtalo de nuevo.',
    )
  } finally {
    limpiar()
  }
  if (r.response.ok) return r.data as T
  const err = aErrorCliente(r.response, r.error)
  if (err.status === 401 && err.codigo === 'sin_sesion') {
    oyentesSinSesion.forEach((o) => o())
  }
  throw err
}

export const api = {
  sesion: (): Promise<EstadoSesion> =>
    ejecutar(PLAZO_MS.corto, (signal) => cliente.GET('/api/sesion', { signal })),

  acceso: (codigo: string): Promise<void> =>
    ejecutar(PLAZO_MS.corto, (signal) =>
      cliente.POST('/api/acceso', { body: { codigo }, signal }),
    ).then(() => undefined),

  salir: (): Promise<void> =>
    ejecutar(PLAZO_MS.corto, (signal) => cliente.POST('/api/salir', { signal })).then(
      () => undefined,
    ),

  salud: (): Promise<EstadoServicio> =>
    ejecutar(PLAZO_MS.corto, (signal) => cliente.GET('/api/salud', { signal })),

  encender: (): Promise<EstadoServicio> =>
    ejecutar(PLAZO_MS.corto, (signal) => cliente.POST('/api/motor/encender', { signal })),

  idiomas: (): Promise<IdiomaInfo[]> =>
    ejecutar(PLAZO_MS.corto, (signal) => cliente.GET('/api/idiomas', { signal })),

  debilidades: (): Promise<CategoriaInfo[]> =>
    ejecutar(PLAZO_MS.corto, (signal) => cliente.GET('/api/debilidades', { signal })),

  ejemplos: (): Promise<TextoEjemplo[]> =>
    ejecutar(PLAZO_MS.corto, (signal) => cliente.GET('/api/ejemplos', { signal })),

  nivel: (texto: string, idioma: CodigoIdioma | 'auto'): Promise<ResultadoNivel> =>
    ejecutar(PLAZO_MS.texto, (signal) =>
      cliente.POST('/api/nivel', { body: { texto, idioma }, signal }),
    ),

  voz: (audio: Blob, idioma: CodigoIdioma | 'auto', modoMixto: boolean): Promise<TrabajoCreado> => {
    // Solo el tipo base: la pasarela valida contra audio/webm, audio/ogg, etc.
    const tipo = (audio.type.split(';')[0] ?? '').trim() || 'audio/webm'
    return ejecutar(PLAZO_MS.voz, (signal) =>
      cliente.POST('/api/voz', {
        params: { query: { idioma, modo_mixto: modoMixto } },
        // El esquema declara el cuerpo como cadena binaria; se envía el Blob tal cual.
        body: audio as unknown as string,
        bodySerializer: (cuerpo: unknown) => cuerpo as BodyInit,
        headers: { 'Content-Type': tipo },
        signal,
      } as never),
    ) as Promise<TrabajoCreado>
  },

  practica: (
    categorias: Categoria[],
    nivel: Nivel,
    modo: ModoPractica,
  ): Promise<TrabajoCreado> =>
    ejecutar(PLAZO_MS.corto, (signal) =>
      cliente.POST('/api/practica', { body: { categorias, nivel, modo }, signal }),
    ),

  trabajo: (id: string): Promise<EstadoTrabajo> =>
    ejecutar(PLAZO_MS.corto, (signal) =>
      cliente.GET('/api/trabajos/{id}', { params: { path: { id } }, signal }),
    ),

  calificar: (ejercicio: Ejercicio, respuesta: string): Promise<Resultado> =>
    ejecutar(PLAZO_MS.texto, (signal) =>
      cliente.POST('/api/calificar', { body: { ejercicio, respuesta }, signal }),
    ),
}
