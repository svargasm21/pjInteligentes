import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { api, ErrorCliente } from '../api/cliente'
import { Alerta } from '../componentes/Alerta'
import { AVISO_AUDIO, AVISO_ESTIMACION } from '../api/tipos'
import { Icono, Logo } from '../componentes/Icono'

const ESPERA_POR_DEFECTO_S = 30

export function Codigo({ alEntrar, alAcerca }: { alEntrar: () => void; alAcerca: () => void }) {
  const [codigo, setCodigo] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [bloqueado, setBloqueado] = useState(false)
  const campo = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (error && !bloqueado) campo.current?.focus()
  }, [error, bloqueado])

  async function enviar(ev: FormEvent) {
    ev.preventDefault()
    if (enviando || bloqueado || codigo.length === 0) return
    setEnviando(true)
    setError(null)
    try {
      await api.acceso(codigo)
      setCodigo('')
      alEntrar()
    } catch (e) {
      if (e instanceof ErrorCliente && e.status === 429) {
        setBloqueado(true)
        setError(e.message)
        setTimeout(() => setBloqueado(false), (e.reintentarEn ?? ESPERA_POR_DEFECTO_S) * 1000)
      } else {
        setError(e instanceof ErrorCliente ? e.message : 'No pude comprobar el código. Prueba de nuevo.')
      }
    } finally {
      setEnviando(false)
    }
  }

  const invalido = error !== null && !bloqueado

  return (
    <>
      <header className="cabecera cabecera-publica">
        <span className="marca">
          <Logo />
        </span>
        <div className="cabecera-fin">
          <button type="button" className="boton boton-fantasma boton-peq" onClick={alAcerca}>
            <Icono nombre="info" />
            Acerca de Gapwise
          </button>
        </div>
      </header>

      <main className="acceso-pantalla" id="contenido">
        <div className="acceso-caja">
          <div className="portada">
            <span className="sobretitulo">Proyecto académico · demo</span>
            <h1>
              ¿Qué nivel muestra tu <em>texto</em>? De A1 a C2, en seis idiomas.
            </h1>
            <p className="suave" style={{ fontSize: 'var(--texto-l)' }}>
              Gapwise estima el nivel MCER (A1–C2) de un texto o de tu voz en seis idiomas y te propone práctica por
              tema.
            </p>
            <div className="niveles-deco" aria-hidden="true">
              {['A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((n) => (
                <span key={n}>{n}</span>
              ))}
            </div>
            <ul className="rasgos">
              <li>
                <span className="burbuja">
                  <Icono nombre="texto" />
                </span>
                Nivel de un texto en 6 idiomas
              </li>
              <li>
                <span className="burbuja burbuja-acento">
                  <Icono nombre="micro" />
                </span>
                Transcripción y fluidez de tu voz
              </li>
              <li>
                <span className="burbuja burbuja-exito">
                  <Icono nombre="diana" />
                </span>
                Ejercicios de inglés con corrección
              </li>
            </ul>
          </div>

          <div className="pila">
            <form className="tarjeta tarjeta-protagonista pila" aria-labelledby="form-titulo" onSubmit={(ev) => void enviar(ev)}>
              <div className="tarjeta-titulo" style={{ margin: 0 }}>
                <span className="burbuja">
                  <Icono nombre="candado" />
                </span>
                <div>
                  <h2 id="form-titulo">Entrar</h2>
                  <p className="peq suave">Acceso con código para el jurado y el equipo.</p>
                </div>
              </div>
              <div className="campo">
                <label htmlFor="codigo-acceso">Código de acceso</label>
                <input
                  id="codigo-acceso"
                  ref={campo}
                  className={`entrada entrada-codigo${invalido ? ' entrada-error' : ''}`}
                  type="password"
                  autoComplete="off"
                  maxLength={128}
                  value={codigo}
                  disabled={bloqueado}
                  onChange={(e) => setCodigo(e.target.value)}
                  aria-invalid={invalido ? true : undefined}
                  aria-describedby={invalido ? 'error-codigo' : 'ayuda-codigo'}
                />
                {invalido ? (
                  <p id="error-codigo" className="error-campo" role="alert">
                    <Icono nombre="alerta" />
                    {error}
                  </p>
                ) : (
                  <p id="ayuda-codigo" className="ayuda">
                    Te lo da el equipo de Gapwise.
                  </p>
                )}
              </div>
              {bloqueado && (
                <Alerta tipo="aviso" icono="reloj" titulo="Demasiados intentos">
                  {error ?? 'Espera un momento antes de volver a probar.'}
                </Alerta>
              )}
              {enviando ? (
                <button type="submit" className="boton boton-ancho" aria-disabled="true">
                  <span className="girador" aria-hidden="true" />
                  Comprobando…
                </button>
              ) : (
                <button type="submit" className="boton boton-ancho" disabled={codigo.length === 0 || bloqueado}>
                  Entrar
                  {codigo.length > 0 && !bloqueado && <Icono nombre="flecha" />}
                </button>
              )}
            </form>
            <p className="aviso-sello" role="note">
              <Icono nombre="escudo" />
              <span>
                {AVISO_ESTIMACION} {AVISO_AUDIO}
              </span>
            </p>
          </div>
        </div>
      </main>
    </>
  )
}
