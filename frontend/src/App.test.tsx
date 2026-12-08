import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import {
  NIVEL_NULO,
  PRACTICA,
  SALUD_APAGADO,
  SALUD_APAGADO_SIN_ENCENDER,
  SALUD_ENCENDIENDO,
  SALUD_LISTO,
  trabajoListoVoz,
} from './pruebas/datos'
import { conSalud, renderApp, usuario } from './pruebas/ayudas'
import { errorApi, servidor } from './pruebas/servidor'

async function irA(u: ReturnType<typeof usuario>, nombre: string) {
  // Hay dos navegaciones (superior e inferior); el CSS muestra una según el ancho.
  const navs = await screen.findAllByRole('navigation', { name: 'Principal' })
  await u.click(within(navs[0] as HTMLElement).getByRole('button', { name: nombre }))
}

async function tarjetaMotor() {
  return screen.findByRole('region', { name: 'Estado del motor de IA' })
}

describe('acceso', () => {
  it('sin sesión pide el código y entra con uno válido', async () => {
    servidor.use(http.get('/api/sesion', () => HttpResponse.json({ activa: false, expira: null })))
    const u = usuario()
    renderApp()
    const campo = await screen.findByLabelText('Código de acceso')
    expect(screen.getByRole('button', { name: 'Entrar' })).toBeDisabled()
    await u.type(campo, 'mi-codigo-largo')
    await u.click(screen.getByRole('button', { name: 'Entrar' }))
    expect(await screen.findByRole('heading', { name: '¿Qué quieres hacer hoy?' })).toBeInTheDocument()
  })

  it('muestra el mensaje cuando el código es incorrecto', async () => {
    servidor.use(
      http.get('/api/sesion', () => HttpResponse.json({ activa: false, expira: null })),
      http.post('/api/acceso', () => errorApi(401, 'codigo_invalido', 'El código de acceso no es correcto.')),
    )
    const u = usuario()
    renderApp()
    await u.type(await screen.findByLabelText('Código de acceso'), 'incorrecto')
    await u.click(screen.getByRole('button', { name: 'Entrar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('El código de acceso no es correcto.')
  })

  it('un 401 en una llamada lleva a la pantalla del código', async () => {
    servidor.use(http.post('/api/nivel', () => errorApi(401, 'sin_sesion', 'Tu sesión no es válida o caducó.')))
    const u = usuario()
    renderApp()
    await irA(u, 'Texto')
    await u.type(await screen.findByLabelText('Tu texto'), 'Hello there')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Analizar texto' })).toBeEnabled())
    await u.click(screen.getByRole('button', { name: 'Analizar texto' }))
    expect(await screen.findByLabelText('Código de acceso')).toBeInTheDocument()
  })

  it('si no se puede comprobar la sesión ofrece reintentar', async () => {
    servidor.use(http.get('/api/sesion', () => HttpResponse.error()))
    renderApp()
    expect(await screen.findByRole('alert')).toHaveTextContent('No pude conectar')
    expect(screen.getByRole('button', { name: 'Reintentar' })).toBeInTheDocument()
  })
})

describe('Acerca de sin sesión', () => {
  it('es visible desde la pantalla del código sin llamar a rutas con sesión', async () => {
    const llamadas: string[] = []
    servidor.use(
      http.get('/api/sesion', () => HttpResponse.json({ activa: false, expira: null })),
      http.all('/api/*', ({ request }) => {
        llamadas.push(new URL(request.url).pathname)
        return HttpResponse.json({}, { status: 500 })
      }),
    )
    const u = usuario()
    renderApp()
    await u.click(await screen.findByRole('button', { name: 'Acerca de Gapwise' }))
    expect(screen.getByRole('heading', { name: 'Acerca de Gapwise' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Para el jurado' })).toBeInTheDocument()
    expect(screen.getByText(/no certifica el nivel de una persona; en los textos de prueba/)).toBeInTheDocument()
    expect(screen.queryByLabelText('Código de acceso')).not.toBeInTheDocument()
    expect(llamadas.filter((p) => p !== '/api/sesion')).toEqual([])
    await u.click(screen.getByRole('button', { name: 'Volver' }))
    expect(await screen.findByLabelText('Código de acceso')).toBeInTheDocument()
  })
})

describe('motor apagado (modo degradado, RF-13)', () => {
  it('deshabilita los análisis con el motivo y ofrece encender si se puede', async () => {
    conSalud(SALUD_APAGADO)
    const u = usuario()
    renderApp()
    expect(await within(await tarjetaMotor()).findByText('Motor de IA apagado')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Encender motor de IA' })).toBeEnabled()

    await irA(u, 'Texto')
    await u.type(screen.getByLabelText('Tu texto'), 'Some text')
    const boton = screen.getByRole('button', { name: 'Analizar texto' })
    expect(boton).toBeDisabled()
    expect(screen.getByText(/está apagado\. Enciéndelo para usar esta función/, { selector: '#motivo-texto' })).toBeInTheDocument()

    await irA(u, 'Voz')
    expect(screen.getByRole('button', { name: 'Analizar grabación' })).toBeDisabled()
    await irA(u, 'Practicar')
    await u.click(await screen.findByLabelText('Preposiciones'))
    expect(screen.getByRole('button', { name: 'Generar ejercicios' })).toBeDisabled()
    expect(screen.getByText(/está apagado\. Tu selección se mantiene/, { selector: '#motivo-practica' })).toBeInTheDocument()
  })

  it('no ofrece encender si la pasarela dice que no se puede', async () => {
    conSalud(SALUD_APAGADO_SIN_ENCENDER)
    renderApp()
    expect(await within(await tarjetaMotor()).findByText('Motor de IA no disponible')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Encender motor de IA' })).not.toBeInTheDocument()
  })

  it('Acerca de y el selector de debilidades funcionan sin motor', async () => {
    conSalud(SALUD_APAGADO)
    const u = usuario()
    renderApp()
    await irA(u, 'Acerca de')
    expect(screen.getByRole('heading', { name: 'Acerca de Gapwise' })).toBeInTheDocument()
    // La cifra aparece en la tarjeta y en la tabla plegable.
    expect(screen.getAllByText('87,9')).toHaveLength(2)
    await irA(u, 'Practicar')
    const casilla = await screen.findByLabelText('Tiempos verbales')
    await u.click(casilla)
    expect(casilla).toBeChecked()
    expect(screen.getByText('1 de 3 elegidos')).toBeInTheDocument()
  })

  it('al encender muestra encendiendo con el tiempo transcurrido', async () => {
    conSalud(SALUD_APAGADO)
    servidor.use(http.post('/api/motor/encender', () => HttpResponse.json(SALUD_ENCENDIENDO, { status: 202 })))
    const u = usuario()
    renderApp()
    await u.click(await screen.findByRole('button', { name: 'Encender motor de IA' }))
    const motor = await tarjetaMotor()
    expect(await within(motor).findByText('Encendiendo el motor de IA')).toBeInTheDocument()
    expect(within(motor).getByRole('timer')).toHaveTextContent(/0:2\d/)
    expect(screen.queryByRole('button', { name: 'Encender motor de IA' })).not.toBeInTheDocument()
  })

  it('un 503 motor_encendiendo muestra el mensaje y vuelve a consultar el estado', async () => {
    let consultas = 0
    servidor.use(
      http.get('/api/salud', () => {
        consultas += 1
        return HttpResponse.json(SALUD_LISTO)
      }),
      http.post('/api/nivel', () =>
        errorApi(503, 'motor_encendiendo', 'El motor de IA se está encendiendo (1–2 minutos).', { 'Retry-After': '30' }),
      ),
    )
    const u = usuario()
    renderApp()
    await irA(u, 'Texto')
    await u.type(screen.getByLabelText('Tu texto'), 'Hello')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Analizar texto' })).toBeEnabled())
    const antes = consultas
    await u.click(screen.getByRole('button', { name: 'Analizar texto' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('se está encendiendo')
    await waitFor(() => expect(consultas).toBeGreaterThan(antes))
  })
})

describe('analizar texto', () => {
  it('muestra nivel, barras en % con coma, avisos y el aviso de estimación', async () => {
    const u = usuario()
    renderApp()
    await irA(u, 'Texto')
    await u.type(await screen.findByLabelText('Tu texto'), 'Last weekend I went to the beach.')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Analizar texto' })).toBeEnabled())
    await u.click(screen.getByRole('button', { name: 'Analizar texto' }))

    const region = await screen.findByRole('region', { name: 'Resultado del análisis de nivel' })
    expect(within(region).getByText('Nivel estimado: B1 · Umbral')).toBeInTheDocument()
    expect(within(region).getByRole('img', { name: 'Nivel estimado B1, probabilidad 62,5 %' })).toBeInTheDocument()
    expect(within(region).getByRole('list', { name: 'Probabilidad por nivel' })).toHaveTextContent('62,5 %')
    expect(within(region).getByText('El texto es corto; el resultado es poco fiable.')).toBeInTheDocument()
    expect(within(region).getByRole('note')).toHaveTextContent(
      'Es una estimación del nivel del texto, no certifica el nivel de una persona.',
    )
  })

  it('con nivel nulo no inventa un nivel y muestra el aviso (RF-09)', async () => {
    servidor.use(http.post('/api/nivel', () => HttpResponse.json(NIVEL_NULO)))
    const u = usuario()
    renderApp()
    await irA(u, 'Texto')
    await u.type(await screen.findByLabelText('Tu texto'), 'Das ist ein Text.')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Analizar texto' })).toBeEnabled())
    await u.click(screen.getByRole('button', { name: 'Analizar texto' }))
    expect(await screen.findByText(/No pude estimar el nivel/)).toBeInTheDocument()
    expect(screen.getByText('No puedo estimar el nivel en alemán.')).toBeInTheDocument()
    expect(screen.queryByText(/Nivel estimado/)).not.toBeInTheDocument()
    expect(screen.queryByRole('img', { name: /Nivel estimado/ })).not.toBeInTheDocument()
    // Aun sin nivel, el aviso de estimación sigue junto al resultado.
    const region = screen.getByRole('region', { name: 'Resultado del análisis de nivel' })
    expect(within(region).getByRole('note')).toHaveTextContent('no certifica el nivel de una persona')
  })

  it('carga un texto de ejemplo con su idioma', async () => {
    const u = usuario()
    renderApp()
    await irA(u, 'Texto')
    await u.click(await screen.findByRole('button', { name: /Un fin de semana/ }))
    expect(screen.getByLabelText('Tu texto')).toHaveValue('Last weekend I went to the beach with my family.')
    expect(screen.getByRole('radio', { name: /Inglés/ })).toBeChecked()
  })

  it('los errores de la API se muestran en español', async () => {
    servidor.use(http.post('/api/nivel', () => errorApi(504, 'tiempo_agotado', 'El motor tardó demasiado en responder.')))
    const u = usuario()
    renderApp()
    await irA(u, 'Texto')
    await u.type(await screen.findByLabelText('Tu texto'), 'Hello')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Analizar texto' })).toBeEnabled())
    await u.click(screen.getByRole('button', { name: 'Analizar texto' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('El motor tardó demasiado en responder.')
  })
})

describe('practicar', () => {
  it('0 o 4 categorías dejan el botón deshabilitado', async () => {
    const u = usuario()
    renderApp()
    await irA(u, 'Practicar')
    const boton = await screen.findByRole('button', { name: 'Generar ejercicios' })
    await screen.findByLabelText('Preposiciones')
    await waitFor(() => expect(boton).toBeDisabled()) // 0 elegidas
    expect(screen.getByText('Elige entre 1 y 3 temas para generar la práctica.')).toBeInTheDocument()

    for (const n of ['Preposiciones', 'Concordancia', 'Forma verbal']) {
      await u.click(screen.getByLabelText(n))
    }
    expect(boton).toBeEnabled()
    // Con 3 elegidas el resto queda deshabilitado: no se puede llegar a 4.
    expect(screen.getByLabelText('Tiempos verbales')).toBeDisabled()
    expect(screen.getByText('Ya elegiste 3. Quita uno para cambiarlo por otro.')).toBeInTheDocument()
  })

  it('marca ortografía y puntuación como desaconsejadas', async () => {
    const u = usuario()
    renderApp()
    await irA(u, 'Practicar')
    const ortografia = await screen.findByLabelText('Ortografía')
    expect(ortografia).toHaveAccessibleDescription(/Desaconsejada/)
    expect(ortografia).not.toHaveAccessibleDescription(/para practicar con este sistema/)
    expect(screen.getByLabelText('Tiempos verbales')).not.toHaveAccessibleDescription(/Desaconsejada/)
  })

  it('envía la solicitud, espera el trabajo y permite calificar', async () => {
    let cuerpo: unknown = null
    servidor.use(
      http.post('/api/practica', async ({ request }) => {
        cuerpo = await request.json()
        return HttpResponse.json({ id: 'trabajo-1', tipo: 'practica', estado: 'en_cola', posicion: 0 }, { status: 202 })
      }),
    )
    const u = usuario()
    renderApp()
    await irA(u, 'Practicar')
    await u.click(await screen.findByLabelText('Preposiciones'))
    await u.click(screen.getByRole('radio', { name: 'B2' }))
    await u.click(screen.getByRole('button', { name: 'Generar ejercicios' }))
    expect(await screen.findByText(/En cola|Enviando la solicitud|Generando tus ejercicios/)).toBeInTheDocument()
    expect(cuerpo).toEqual({ categorias: ['preposiciones'], nivel: 'B2', modo: 'personalizado' })

    const ejercicio = await screen.findByText(
      (_, el) => el?.classList.contains('enunciado') === true && /^She is interested\s*hueco\s*music\.$/.test(el.textContent),
      {},
      { timeout: 6000 },
    )
    expect(ejercicio).toBeInTheDocument()
    const tarjeta = ejercicio.closest('li') as HTMLElement
    await u.type(within(tarjeta).getByLabelText('Palabra o frase que falta'), 'in')
    await u.click(within(tarjeta).getByRole('button', { name: 'Comprobar' }))
    expect(await within(tarjeta).findByText('¡Muy bien!')).toBeInTheDocument()
    expect(within(tarjeta).getByText('¡Correcta!')).toBeInTheDocument()
    expect(screen.getByText('1 de 2')).toBeInTheDocument() // marcador: comprobados
  }, 15000)

  it('muestra el error del trabajo con su mensaje', async () => {
    servidor.use(
      http.get('/api/trabajos/:id', () =>
        HttpResponse.json({
          id: 'trabajo-1',
          tipo: 'practica',
          estado: 'error',
          segundos: 5,
          error: { codigo: 'error_generacion', mensaje: 'No pude generar ejercicios. Prueba con otros temas.' },
        }),
      ),
    )
    const u = usuario()
    renderApp()
    await irA(u, 'Practicar')
    await u.click(await screen.findByLabelText('Preposiciones'))
    await u.click(screen.getByRole('button', { name: 'Generar ejercicios' }))
    expect(await screen.findByText('No pude generar ejercicios. Prueba con otros temas.', {}, { timeout: 6000 })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Generar ejercicios' })).toBeEnabled()
  }, 15000)

  it('usa el nivel del último texto analizado', async () => {
    const u = usuario()
    renderApp()
    await irA(u, 'Texto')
    await u.type(await screen.findByLabelText('Tu texto'), 'Last weekend I went to the beach.')
    await waitFor(() => expect(screen.getByRole('button', { name: 'Analizar texto' })).toBeEnabled())
    await u.click(screen.getByRole('button', { name: 'Analizar texto' }))
    await screen.findByRole('region', { name: 'Resultado del análisis de nivel' })
    await irA(u, 'Practicar')
    expect(screen.getByRole('radio', { name: 'B1' })).toBeChecked()
    expect(screen.getByText(/nivel de tu último análisis/)).toBeInTheDocument()
  })
})

describe('analizar voz', () => {
  it('sube un archivo, sondea el trabajo y muestra transcripción y fluidez', async () => {
    let tipo: string | null = null
    let query = ''
    let bytes = 0
    servidor.use(
      http.post('/api/voz', async ({ request }) => {
        tipo = request.headers.get('content-type')
        query = new URL(request.url).search
        bytes = (await request.arrayBuffer()).byteLength
        return HttpResponse.json({ id: 'trabajo-voz', tipo: 'voz', estado: 'en_cola', posicion: 1 }, { status: 202 })
      }),
      http.get('/api/trabajos/:id', () => HttpResponse.json(trabajoListoVoz())),
    )
    const u = usuario()
    renderApp()
    await irA(u, 'Voz')
    const archivo = new File([new Uint8Array(1000)], 'audio.webm', { type: 'audio/webm' })
    await u.upload(await screen.findByLabelText(/Sube un archivo de audio/), archivo)
    await u.click(screen.getByRole('switch', { name: /Modo mixto/ }))
    await u.selectOptions(screen.getByLabelText('Idioma de la grabación'), 'es')
    await u.click(screen.getByRole('button', { name: 'Analizar grabación' }))

    const region = await screen.findByRole('region', { name: 'Resultado de la grabación' }, { timeout: 6000 })
    expect(within(region).getByText('Hola, yo vivo en Madrid.')).toBeInTheDocument()
    expect(within(region).getByText('120')).toBeInTheDocument()
    expect(within(region).getByText('Audio con ruido de fondo.')).toBeInTheDocument()
    expect(tipo).toBe('audio/webm')
    expect(query).toContain('idioma=es')
    expect(query).toContain('modo_mixto=true')
    expect(bytes).toBe(1000)
  }, 15000)

  it('rechaza archivos de más de 10 MB sin enviarlos', async () => {
    const u = usuario()
    renderApp()
    await irA(u, 'Voz')
    const grande = new File([new Uint8Array(10 * 1024 * 1024 + 1)], 'grande.wav', { type: 'audio/wav' })
    await u.upload(await screen.findByLabelText(/Sube un archivo de audio/), grande)
    expect(await screen.findByRole('alert')).toHaveTextContent('pasa de 10 MB')
    expect(screen.getByRole('button', { name: 'Analizar grabación' })).toBeDisabled()
  })

  it('un 409 se muestra como error y deja reintentar', async () => {
    servidor.use(
      http.post('/api/voz', () => errorApi(409, 'trabajo_en_curso', 'Ya tienes un análisis en curso. Espera a que termine.')),
    )
    const u = usuario()
    renderApp()
    await irA(u, 'Voz')
    await u.upload(
      await screen.findByLabelText(/Sube un archivo de audio/),
      new File([new Uint8Array(10)], 'a.wav', { type: 'audio/wav' }),
    )
    await u.click(screen.getByRole('button', { name: 'Analizar grabación' }))
    expect(await screen.findByText('Ya tienes un análisis en curso. Espera a que termine.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Analizar grabación' })).toBeEnabled()
  })
})

describe('aviso de estimación', () => {
  it('está siempre visible en la aplicación', async () => {
    renderApp()
    await screen.findByRole('heading', { name: '¿Qué quieres hacer hoy?' })
    expect(screen.getAllByRole('note')[0]).toHaveTextContent(
      'Es una estimación del nivel del texto, no certifica el nivel de una persona. El audio se borra después de transcribirlo.',
    )
  })
})

describe('modo desarrollo de la práctica', () => {
  it('muestra la banda y no repite el aviso en «Práctica parcial»', async () => {
    const aviso = 'Ejercicios de ejemplo escritos a mano (modo desarrollo): no los generó el modelo de lenguaje.'
    servidor.use(
      http.get('/api/trabajos/:id', () =>
        HttpResponse.json({
          id: 'trabajo-1',
          tipo: 'practica',
          estado: 'listo',
          segundos: 1,
          practica: { ...PRACTICA, metadatos: { ...PRACTICA.metadatos, modelo: 'ejemplos-desarrollo', errores: [aviso] } },
        }),
      ),
    )
    const u = usuario()
    renderApp()
    await irA(u, 'Practicar')
    await u.click(await screen.findByLabelText('Preposiciones'))
    await u.click(screen.getByRole('button', { name: 'Generar ejercicios' }))
    expect(await screen.findByText('Modo desarrollo: ejercicios de ejemplo', {}, { timeout: 6000 })).toBeInTheDocument()
    expect(screen.queryByText('Práctica parcial')).not.toBeInTheDocument()
  }, 15000)

  it('sin modo desarrollo no hay banda', async () => {
    const u = usuario()
    renderApp()
    await irA(u, 'Practicar')
    await u.click(await screen.findByLabelText('Preposiciones'))
    await u.click(screen.getByRole('button', { name: 'Generar ejercicios' }))
    await screen.findByText('Tus ejercicios · nivel B1', {}, { timeout: 6000 })
    expect(screen.queryByText('Modo desarrollo: ejercicios de ejemplo')).not.toBeInTheDocument()
  }, 15000)
})

describe('código de acceso: demasiados intentos', () => {
  it('un 429 deshabilita el campo y el botón con un aviso', async () => {
    servidor.use(
      http.get('/api/sesion', () => HttpResponse.json({ activa: false, expira: null })),
      http.post('/api/acceso', () => errorApi(429, 'demasiados_intentos', 'Demasiados intentos. Prueba más tarde.', { 'Retry-After': '60' })),
    )
    const u = usuario()
    renderApp()
    await u.type(await screen.findByLabelText('Código de acceso'), 'abc')
    await u.click(screen.getByRole('button', { name: 'Entrar' }))
    expect(await screen.findByText('Demasiados intentos')).toBeInTheDocument()
    expect(screen.getByLabelText('Código de acceso')).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Entrar' })).toBeDisabled()
  })
})
