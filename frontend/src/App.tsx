import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { alPerderSesion, api, ErrorCliente } from './api/cliente'
import type { Nivel } from './api/tipos'
import { Alerta } from './componentes/Alerta'
import { AvisoEstimacion } from './componentes/AvisoEstimacion'
import { Icono, Logo, Simbolo } from './componentes/Icono'
import type { NombreIcono } from './componentes/Icono'
import { PildoraMotor } from './componentes/PildoraMotor'
import { SaludProvider, useSalud } from './hooks/useSalud'
import { useCarga } from './hooks/useCarga'
import { AcercaDe } from './paginas/AcercaDe'
import { AnalizarTexto } from './paginas/AnalizarTexto'
import { AnalizarVoz } from './paginas/AnalizarVoz'
import { Codigo } from './paginas/Codigo'
import { Inicio } from './paginas/Inicio'
import { Practicar } from './paginas/Practicar'
import type { SugerenciaNivel } from './paginas/Practicar'

export type Pagina = 'inicio' | 'texto' | 'voz' | 'practica' | 'acerca'
type Sesion = 'comprobando' | 'activa' | 'sin' | 'error'

const PAGINAS: { id: Pagina; etiqueta: string; corta: string; icono: NombreIcono }[] = [
  { id: 'inicio', etiqueta: 'Inicio', corta: 'Inicio', icono: 'casa' },
  { id: 'texto', etiqueta: 'Texto', corta: 'Texto', icono: 'texto' },
  { id: 'voz', etiqueta: 'Voz', corta: 'Voz', icono: 'micro' },
  { id: 'practica', etiqueta: 'Practicar', corta: 'Practicar', icono: 'diana' },
  { id: 'acerca', etiqueta: 'Acerca de', corta: 'Acerca', icono: 'info' },
]

/** Contenedor raíz: las container queries (640 y 1024 px) se evalúan sobre `.app`. */
function Marco({ children }: { children: ReactNode }) {
  return <div className="app">{children}</div>
}

export default function App() {
  const [sesion, setSesion] = useState<Sesion>('comprobando')
  const [acercaPublico, setAcercaPublico] = useState(false)
  const [errorSesion, setErrorSesion] = useState<ErrorCliente | null>(null)

  const comprobar = useCallback(() => {
    setSesion('comprobando')
    api
      .sesion()
      .then((s) => setSesion(s.activa ? 'activa' : 'sin'))
      .catch((e: unknown) => {
        setErrorSesion(e instanceof ErrorCliente ? e : null)
        setSesion('error')
      })
  }, [])

  useEffect(() => {
    // Asíncrono para no llamar a setState de forma síncrona dentro del efecto.
    const id = setTimeout(comprobar, 0)
    return () => clearTimeout(id)
  }, [comprobar])
  useEffect(() => alPerderSesion(() => setSesion('sin')), [])

  if (acercaPublico && sesion !== 'activa') {
    return (
      <Marco>
        <a className="saltar" href="#contenido">
          Saltar al contenido
        </a>
        <header className="cabecera">
          <span className="marca">
            <Logo />
          </span>
          <div className="cabecera-fin">
            <button type="button" className="boton boton-secundario boton-peq" onClick={() => setAcercaPublico(false)}>
              <Icono nombre="volver" />
              Volver
            </button>
          </div>
        </header>
        <AvisoEstimacion />
        <main className="contenido" id="contenido" tabIndex={-1}>
          <AcercaDe alEntrar={() => setAcercaPublico(false)} />
        </main>
      </Marco>
    )
  }
  if (sesion === 'comprobando') {
    return (
      <Marco>
        <main className="acceso-pantalla" id="contenido">
          <div className="pila" style={{ justifyItems: 'center', textAlign: 'center' }} role="status">
            <Simbolo tamano={64} />
            <div className="progreso progreso-indeterminado" style={{ width: 160 }}>
              <span />
            </div>
            <p className="suave peq">Cargando…</p>
          </div>
        </main>
      </Marco>
    )
  }
  if (sesion === 'error') {
    const red = !errorSesion || errorSesion.codigo === 'red'
    return (
      <Marco>
        <main className="acceso-pantalla" id="contenido">
          <section
            className="tarjeta tarjeta-protagonista pila"
            style={{ maxWidth: '30rem' }}
            role="alert"
            aria-labelledby="sc-titulo"
          >
            <span className="burbuja" style={{ background: 'var(--color-error-fondo)', color: 'var(--color-error)' }}>
              <Icono nombre="alerta" grande />
            </span>
            <h1 id="sc-titulo" style={{ fontSize: 'var(--texto-xl)' }}>
              {red ? 'No pude conectar con el servidor' : 'No pude comprobar tu sesión'}
            </h1>
            <p className="suave">
              {red
                ? 'Revisa tu conexión e inténtalo de nuevo. Si es la primera visita del día, el servidor puede tardar un minuto en despertar.'
                : errorSesion.message}
            </p>
            <div className="fila">
              <button type="button" className="boton" onClick={comprobar}>
                <Icono nombre="repetir" />
                Reintentar
              </button>
              <button type="button" className="boton boton-secundario" onClick={() => setAcercaPublico(true)}>
                Acerca de Gapwise
              </button>
            </div>
          </section>
        </main>
      </Marco>
    )
  }
  if (sesion === 'sin') {
    return (
      <Marco>
        <Codigo alEntrar={() => setSesion('activa')} alAcerca={() => setAcercaPublico(true)} />
      </Marco>
    )
  }
  return (
    <SaludProvider>
      <Aplicacion alSalir={() => setSesion('sin')} />
    </SaludProvider>
  )
}

function Navegacion({
  clase,
  pagina,
  irA,
  corta,
}: {
  clase: string
  pagina: Pagina
  irA: (p: Pagina) => void
  corta: boolean
}) {
  return (
    <nav className={clase} aria-label="Principal">
      <ul>
        {PAGINAS.map((p) => (
          <li key={p.id}>
            <button type="button" aria-current={pagina === p.id ? 'page' : undefined} onClick={() => irA(p.id)}>
              <Icono nombre={p.icono} />
              {corta ? p.corta : p.etiqueta}
            </button>
          </li>
        ))}
      </ul>
    </nav>
  )
}

function Aplicacion({ alSalir }: { alSalir: () => void }) {
  const [pagina, setPagina] = useState<Pagina>('inicio')
  const [ultimoNivel, setUltimoNivel] = useState<Nivel | null>(null)
  const [sugerencia, setSugerencia] = useState<SugerenciaNivel | null>(null)
  const principal = useRef<HTMLElement>(null)
  const primera = useRef(true)
  const { salud } = useSalud()

  const idiomas = useCarga(api.idiomas)
  const debilidades = useCarga(api.debilidades)
  const ejemplos = useCarga(api.ejemplos)

  // Aviso discreto cuando el motor pasa a «listo» y la persona está en otra pantalla.
  const [motorPrevio, setMotorPrevio] = useState(salud?.motor)
  const [aviso, setAviso] = useState(false)
  if (salud?.motor !== motorPrevio) {
    setMotorPrevio(salud?.motor)
    if (motorPrevio !== undefined && motorPrevio !== 'listo' && salud?.motor === 'listo') setAviso(true)
  }
  useEffect(() => {
    if (!aviso) return
    const id = setTimeout(() => setAviso(false), 8000)
    return () => clearTimeout(id)
  }, [aviso])

  useEffect(() => {
    if (primera.current) {
      primera.current = false
      return
    }
    principal.current?.focus()
    window.scrollTo?.(0, 0)
  }, [pagina])

  async function salir() {
    try {
      await api.salir()
    } finally {
      alSalir()
    }
  }

  const alNivel = useCallback((n: Nivel) => setUltimoNivel(n), [])
  const alPracticar = useCallback((n: Nivel) => {
    setUltimoNivel(n)
    setSugerencia((s) => ({ nivel: n, n: (s?.n ?? 0) + 1 }))
    setPagina('practica')
  }, [])
  const verMotor = useCallback(() => {
    setPagina('inicio')
    setTimeout(() => document.getElementById('motor')?.scrollIntoView?.({ block: 'center' }), 0)
  }, [])
  const listaIdiomas = idiomas.datos ?? []

  return (
    <>
      <Marco>
        <a className="saltar" href="#contenido">
          Saltar al contenido
        </a>
        <header className="cabecera">
          <button type="button" className="marca" aria-label="Gapwise, inicio" onClick={() => setPagina('inicio')}>
            <Logo />
          </button>
          <Navegacion clase="nav-principal" pagina={pagina} irA={setPagina} corta={false} />
          <div className="cabecera-fin">
            <PildoraMotor alAbrir={verMotor} />
            <button
              type="button"
              className="boton boton-fantasma boton-icono"
              aria-label="Salir"
              onClick={() => void salir()}
            >
              <Icono nombre="salir" />
            </button>
          </div>
        </header>
        <AvisoEstimacion />
        <main className="contenido" id="contenido" tabIndex={-1} ref={principal}>
          {idiomas.error && (
            <Alerta
              titulo="No pude cargar los idiomas"
              acciones={
                <button type="button" className="boton boton-secundario boton-peq" onClick={idiomas.recargar}>
                  <Icono nombre="repetir" />
                  Reintentar
                </button>
              }
            >
              {idiomas.error}
            </Alerta>
          )}
          {pagina === 'inicio' && <Inicio irA={setPagina} />}
          {/* Estas pantallas siguen montadas para conservar resultados y sondeos al cambiar de página. */}
          <section hidden={pagina !== 'texto'}>
            <AnalizarTexto
              idiomas={listaIdiomas}
              ejemplos={ejemplos.datos ?? []}
              alNivel={alNivel}
              alPracticar={alPracticar}
            />
          </section>
          <section hidden={pagina !== 'voz'}>
            <AnalizarVoz idiomas={listaIdiomas} alNivel={alNivel} alPracticar={alPracticar} />
          </section>
          <section hidden={pagina !== 'practica'}>
            <Practicar
              categorias={debilidades.datos ?? []}
              cargandoCategorias={debilidades.cargando}
              errorCategorias={debilidades.error}
              reintentarCategorias={debilidades.recargar}
              ultimoNivel={ultimoNivel}
              sugerencia={sugerencia}
            />
          </section>
          {pagina === 'acerca' && <AcercaDe />}
        </main>
        <Navegacion clase="nav-inferior" pagina={pagina} irA={setPagina} corta />
      </Marco>
      <div className="toast-zona" role="status">
        {aviso && pagina !== 'inicio' && (
          <p className="toast">
            <Icono nombre="check" />
            El motor de IA está listo
          </p>
        )}
      </div>
    </>
  )
}
