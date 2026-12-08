import { useEffect, useRef, useState } from 'react'
import { api } from '../api/cliente'
import type { Categoria, CategoriaInfo, ModoPractica, Nivel } from '../api/tipos'
import { Alerta } from '../componentes/Alerta'
import { BandaDesarrollo, MODELO_DESARROLLO } from '../componentes/BandaDesarrollo'
import { Cronometro } from '../componentes/Cronometro'
import { Encabezado } from '../componentes/Encabezado'
import { Icono } from '../componentes/Icono'
import { ListaAvisos } from '../componentes/ListaAvisos'
import { MotivoMotor } from '../componentes/MotivoMotor'
import { Cupo, MAX_CATEGORIAS, SelectorDebilidades } from '../componentes/SelectorDebilidades'
import { SelectorNivel } from '../componentes/SelectorNivel'
import { TarjetaEjercicio } from '../componentes/TarjetaEjercicio'
import { llevarA } from '../enfoque'
import { motivoNoDisponible, useSalud } from '../hooks/useSalud'
import { useTrabajo } from '../hooks/useTrabajo'
import { capitalizar, unirLista } from '../textos'

/** Con modo genérico la pasarela ignora las categorías, pero el esquema exige 1–3. */
const CATEGORIA_RELLENO: Categoria = 'tiempos_verbales'

export interface SugerenciaNivel {
  nivel: Nivel
  /** Cambia en cada petición para que se aplique aunque el nivel sea el mismo. */
  n: number
}

export function Practicar({
  categorias,
  cargandoCategorias,
  errorCategorias,
  reintentarCategorias,
  ultimoNivel,
  sugerencia,
}: {
  categorias: CategoriaInfo[]
  cargandoCategorias: boolean
  errorCategorias: string | null
  reintentarCategorias: () => void
  ultimoNivel: Nivel | null
  sugerencia: SugerenciaNivel | null
}) {
  const { salud, errorSalud, refrescar } = useSalud()
  const [seleccion, setSeleccion] = useState<Categoria[]>([])
  const [modo, setModo] = useState<ModoPractica>('personalizado')
  const [nivelElegido, setNivelElegido] = useState<Nivel | null>(null)
  const [sugerenciaAplicada, setSugerenciaAplicada] = useState(sugerencia?.n ?? 0)
  const [resultados, setResultados] = useState<Record<string, boolean>>({})
  const titulo = useRef<HTMLHeadingElement>(null)

  // «Practicar a nivel X» desde un resultado: el nivel pedido sustituye a una elección anterior.
  if (sugerencia && sugerencia.n !== sugerenciaAplicada) {
    setSugerenciaAplicada(sugerencia.n)
    setNivelElegido(null)
  }
  const nivel: Nivel = nivelElegido ?? ultimoNivel ?? 'B1'

  const trabajo = useTrabajo({
    tipo: 'practica',
    alFallarCreacion: (e) => {
      if (e.status === 503) void refrescar()
    },
  })

  const motivo = motivoNoDisponible(salud, errorSalud, 'practica')
  const motivoCalificar = motivoNoDisponible(salud, errorSalud, 'calificar')
  const ocupado = trabajo.fase === 'creando' || trabajo.fase === 'sondeando'
  const categoriasValidas =
    modo === 'generico' || (seleccion.length >= 1 && seleccion.length <= MAX_CATEGORIAS)
  const puedeEnviar = categoriasValidas && !ocupado && motivo === null
  const plegada = ocupado || trabajo.fase === 'listo'

  const practica = trabajo.fase === 'listo' ? trabajo.estado?.practica : null
  const est = trabajo.estado

  useEffect(() => {
    if (practica) llevarA(titulo.current)
  }, [practica])

  function generar() {
    if (!puedeEnviar) return
    const cats =
      modo === 'generico' && seleccion.length === 0
        ? [CATEGORIA_RELLENO]
        : seleccion.slice(0, MAX_CATEGORIAS)
    setResultados({})
    void trabajo.iniciar(() => api.practica(cats, nivel, modo))
  }

  const etiqueta = (id: string) => categorias.find((c) => c.id === id)?.etiqueta_es ?? id
  const nombresTemas = seleccion.map(etiqueta)
  const resumenTemas = modo === 'generico' ? ['Genérica'] : nombresTemas

  const jobId = est?.id ?? ''
  const total = practica?.ejercicios.length ?? 0
  const claves = (practica?.ejercicios ?? []).map((e, i) => `${jobId}-${e.id ?? i}`)
  const comprobados = claves.filter((k) => k in resultados).length
  const correctas = claves.filter((k) => resultados[k] === true).length
  const porRepasar = claves.filter((k) => resultados[k] === false).length

  const enDesarrollo = practica?.metadatos.modelo === MODELO_DESARROLLO
  const erroresMeta = practica?.metadatos.errores ?? []
  const avisoDesarrollo = erroresMeta.find((e) => /modo desarrollo/i.test(e))
  const erroresParciales = enDesarrollo ? erroresMeta.filter((e) => !/modo desarrollo/i.test(e)) : erroresMeta
  const temasDelResultado = unirLista(
    [...new Set((practica?.ejercicios ?? []).map((e) => etiqueta(e.debilidad).toLowerCase()))],
  )

  function otraVez() {
    trabajo.reiniciar()
  }

  return (
    <div className="pagina-vista">
      <Encabezado sobretitulo="Práctica en inglés" titulo="Practicar por tema">
        Elige los temas que te cuestan y genera ejercicios de inglés con corrección al momento. Es práctica por tema
        elegido: no se basa en tus errores reales.
      </Encabezado>

      {!plegada && (
        <section className="tarjeta pasos-practica" aria-label="Configurar la práctica">
          <div>
            <h2 className="paso-titulo">Tipo de práctica</h2>
            <fieldset className="segmentado segmentado-dos">
              <legend className="solo-lector">Tipo de práctica</legend>
              <label>
                <input
                  type="radio"
                  name="modo"
                  checked={modo === 'personalizado'}
                  onChange={() => setModo('personalizado')}
                />
                Por temas elegidos
              </label>
              <label>
                <input type="radio" name="modo" checked={modo === 'generico'} onChange={() => setModo('generico')} />
                Genérica para mi nivel
              </label>
            </fieldset>
          </div>

          {modo === 'personalizado' ? (
            <div>
              <div className="fila entre" style={{ marginBottom: 'var(--espacio-3)' }}>
                <h2 className="paso-titulo" style={{ margin: 0 }}>
                  Temas (de 1 a 3)
                </h2>
                <Cupo cuantas={seleccion.length} />
              </div>
              {cargandoCategorias ? (
                <p role="status" className="ayuda">
                  Cargando los temas…
                </p>
              ) : errorCategorias ? (
                <Alerta
                  titulo="No pude cargar los temas"
                  acciones={
                    <button type="button" className="boton boton-secundario boton-peq" onClick={reintentarCategorias}>
                      <Icono nombre="repetir" />
                      Reintentar
                    </button>
                  }
                >
                  {errorCategorias}
                </Alerta>
              ) : categorias.length === 0 ? (
                <p className="ayuda">No hay temas disponibles por ahora.</p>
              ) : (
                <SelectorDebilidades categorias={categorias} seleccion={seleccion} alCambiar={setSeleccion} />
              )}
            </div>
          ) : (
            <Alerta tipo="info" titulo="Práctica genérica">
              Ejercicios variados para tu nivel sobre los errores más frecuentes de los estudiantes. No necesitas
              elegir temas.
            </Alerta>
          )}

          <div>
            <h2 className="paso-titulo">Nivel de los ejercicios</h2>
            <SelectorNivel valor={nivel} alCambiar={setNivelElegido} />
            <p className="ayuda" style={{ marginTop: 8 }}>
              <Icono nombre="grafico" />{' '}
              {ultimoNivel && nivelElegido === null
                ? `Usamos ${ultimoNivel}, el nivel de tu último análisis. Puedes cambiarlo.`
                : 'Elige el nivel de los ejercicios.'}
            </p>
          </div>

          <div className="pila-s">
            <button
              type="button"
              className="boton"
              onClick={generar}
              disabled={!puedeEnviar}
              aria-describedby={motivo ? 'motivo-practica' : categoriasValidas ? undefined : 'motivo-cat'}
            >
              {puedeEnviar && <Icono nombre="chispa" />}
              Generar ejercicios
            </button>
            {motivo ? (
              <MotivoMotor id="motivo-practica" funcion="practica" />
            ) : (
              !categoriasValidas && (
                <p id="motivo-cat" className="ayuda">
                  Elige entre 1 y 3 temas para generar la práctica.
                </p>
              )
            )}
          </div>
        </section>
      )}

      {trabajo.fase === 'error' && trabajo.error && (
        <Alerta
          titulo="No pude generar los ejercicios"
          acciones={
            <button
              type="button"
              className="boton boton-secundario boton-peq"
              onClick={generar}
              disabled={!puedeEnviar}
            >
              <Icono nombre="repetir" />
              Reintentar
            </button>
          }
        >
          {trabajo.error.mensaje}
        </Alerta>
      )}

      {plegada && (
        <div className="tarjeta tarjeta-plana fila entre resumen-practica">
          <div className="fila">
            {resumenTemas.map((t) => (
              <span key={t} className="etiqueta-peq etiqueta-primario">
                {capitalizar(t)}
              </span>
            ))}
            <span className="etiqueta-peq">Nivel {nivel}</span>
            <span className="etiqueta-peq">{modo === 'generico' ? 'Genérica' : 'Por temas'}</span>
          </div>
          <button type="button" className="boton boton-fantasma boton-peq" onClick={otraVez} disabled={ocupado}>
            Cambiar
          </button>
        </div>
      )}

      {ocupado && (
        <section
          className="tarjeta tarjeta-protagonista pila"
          aria-live="polite"
          aria-label="Generando ejercicios"
        >
          <div className="motor-cabeza">
            <span className="burbuja burbuja-exito" style={{ width: 56, height: 56, borderRadius: 18 }}>
              <Icono nombre="chispa" grande />
            </span>
            <div className="pila-s">
              <p className="motor-estado">
                <span className="punto punto-encendiendo" aria-hidden="true" />
                {trabajo.fase === 'creando'
                  ? 'Enviando la solicitud'
                  : est?.estado === 'en_cola'
                    ? `En cola${est.posicion ? ` · posición ${est.posicion}` : ''}`
                    : 'Generando tus ejercicios'}
              </p>
              <p className="suave peq" role="status">
                {trabajo.fase === 'creando'
                  ? 'Preparando tu práctica…'
                  : est?.estado === 'en_cola'
                    ? 'Hay otras solicitudes antes que la tuya. Empezamos en cuanto terminen.'
                    : `El modelo de lenguaje (Qwen3) está escribiendo ejercicios${
                        modo === 'generico' || nombresTemas.length === 0
                          ? ' variados'
                          : ` de ${unirLista(nombresTemas.map((t) => t.toLowerCase()))}`
                      } a nivel ${nivel}. ${est?.progreso ? `${est.progreso}. ` : ''}Puede tardar un par de minutos.`}
              </p>
            </div>
            <Cronometro desde={trabajo.iniciadoEn} />
          </div>
          <div className="progreso progreso-indeterminado" role="progressbar" aria-label="Generando ejercicios">
            <span />
          </div>
          <div className="pila-s" aria-hidden="true">
            {[1, 0.7, 0.4].map((o) => (
              <span key={o} className="esqueleto esq-linea" style={{ height: 84, borderRadius: 'var(--radio-l)', opacity: o }} />
            ))}
          </div>
        </section>
      )}

      {practica && (
        <section className="pila" aria-labelledby="ej-titulo">
          {enDesarrollo && (
            <BandaDesarrollo
              texto={
                avisoDesarrollo ??
                'Ejercicios de ejemplo escritos a mano (modo desarrollo): no los generó el modelo de lenguaje.'
              }
            />
          )}
          {erroresParciales.length > 0 && <ListaAvisos titulo="Práctica parcial" avisos={erroresParciales} />}

          <div className="pila-s">
            <h2 id="ej-titulo" ref={titulo} tabIndex={-1} className="titulo-foco">
              Tus ejercicios · nivel {practica.nivel}
            </h2>
            {total > 0 && (
              <p className="peq suave">
                {total} {total === 1 ? 'ejercicio' : 'ejercicios'} · {temasDelResultado}
              </p>
            )}
          </div>

          {total === 0 ? (
            <Alerta
              tipo="aviso"
              titulo="No se generaron ejercicios"
              acciones={
                <>
                  <button type="button" className="boton boton-peq" onClick={generar} disabled={!puedeEnviar}>
                    Generar de nuevo
                  </button>
                  <button
                    type="button"
                    className="boton boton-secundario boton-peq"
                    onClick={() => {
                      setModo('generico')
                      trabajo.reiniciar()
                    }}
                  >
                    Probar la genérica
                  </button>
                </>
              }
            >
              El modelo no produjo ejercicios válidos para estos temas. Prueba de nuevo, con otros temas o con la
              práctica genérica.
            </Alerta>
          ) : (
            <>
              <div className="tarjeta marcador" style={{ padding: 'var(--espacio-4)' }}>
                <span className="peq" role="status">
                  <strong className="num">
                    {comprobados} de {total}
                  </strong>{' '}
                  comprobados
                </span>
                <div
                  className="progreso"
                  role="progressbar"
                  aria-label="Ejercicios comprobados"
                  aria-valuemin={0}
                  aria-valuemax={total}
                  aria-valuenow={comprobados}
                >
                  <span style={{ width: `${(comprobados / total) * 100}%` }} />
                </div>
                <span className="fila peq">
                  <span className="etiqueta-peq etiqueta-exito">
                    <Icono nombre="check" />
                    {correctas} {correctas === 1 ? 'correcta' : 'correctas'}
                  </span>
                  <span className="etiqueta-peq etiqueta-error">
                    <Icono nombre="cruz" />
                    {porRepasar} por repasar
                  </span>
                </span>
              </div>

              <ol className="ejercicios">
                {practica.ejercicios.map((e, i) => {
                  const clave = claves[i] ?? String(i)
                  return (
                    <TarjetaEjercicio
                      key={clave}
                      ejercicio={e}
                      numero={i + 1}
                      etiquetaDebilidad={etiqueta(e.debilidad)}
                      motivoBloqueo={motivoCalificar}
                      idMotivo="motivo-calificar"
                      alFallarMotor={() => void refrescar()}
                      alResultado={(c) =>
                        setResultados((r) => {
                          const nuevo = { ...r }
                          if (c === null) delete nuevo[clave]
                          else nuevo[clave] = c
                          return nuevo
                        })
                      }
                    />
                  )
                })}
              </ol>
              {motivoCalificar && <MotivoMotor id="motivo-calificar" funcion="calificar" />}

              <div className="tarjeta tarjeta-plana fila entre">
                <p>
                  <strong>¿Otra ronda?</strong>{' '}
                  <span className="suave peq">
                    Genera ejercicios nuevos con los mismos temas o cambia la selección.
                  </span>
                </p>
                <div className="fila">
                  <button type="button" className="boton" onClick={generar} disabled={!puedeEnviar}>
                    <Icono nombre="repetir" />
                    Generar otros
                  </button>
                  <button type="button" className="boton boton-secundario" onClick={otraVez}>
                    Cambiar temas
                  </button>
                </div>
              </div>
            </>
          )}
        </section>
      )}
    </div>
  )
}
