import { Fragment } from 'react'
import type { Ref } from 'react'
import { NIVELES } from '../api/tipos'
import type { Nivel, ResultadoNivel } from '../api/tipos'
import { decimal, porcentaje } from '../formato'
import { NOMBRE_NIVEL, PALABRAS_MODELO, capitalizar, nombreIdioma } from '../textos'
import { Alerta } from './Alerta'
import { AvisoEstimacion } from './AvisoEstimacion'
import { BarrasProbabilidad } from './BarrasProbabilidad'
import { Icono } from './Icono'

const CIRCUNFERENCIA = 2 * Math.PI * 54

function Anillo({ nivel, p }: { nivel: Nivel; p: number }) {
  return (
    <div className="anillo" role="img" aria-label={`Nivel estimado ${nivel}, probabilidad ${porcentaje(p)}`}>
      <svg viewBox="0 0 132 132" aria-hidden="true">
        <circle className="pista" cx="66" cy="66" r="54" fill="none" strokeWidth="12" />
        <circle
          className="arco"
          cx="66"
          cy="66"
          r="54"
          fill="none"
          strokeWidth="12"
          strokeDasharray={CIRCUNFERENCIA}
          strokeDashoffset={CIRCUNFERENCIA * (1 - Math.min(1, Math.max(0, p)))}
        />
      </svg>
      <span className="cifra">{nivel}</span>
      <span className="bajo num">{porcentaje(p)}</span>
    </div>
  )
}

function Escala({ nivel, vecinos }: { nivel: Nivel | null; vecinos: Nivel[] }) {
  return (
    <ol className="escala" aria-label={nivel ? 'Escala MCER' : 'Escala MCER, sin nivel estimado'}>
      {NIVELES.map((n) => (
        <li
          key={n}
          className={n === nivel ? 'estimado' : vecinos.includes(n) ? 'vecino' : undefined}
          aria-current={n === nivel ? 'true' : undefined}
        >
          {n}
        </li>
      ))}
    </ol>
  )
}

function Vecinos({ vecinos, p }: { vecinos: Nivel[]; p: Partial<Record<Nivel, number>> }) {
  if (vecinos.length === 0) return null
  return (
    <p className="suave peq">
      {vecinos.length === 1 ? 'También es probable: ' : 'También son probables: '}
      {vecinos.map((v, i) => (
        <Fragment key={v}>
          {i > 0 && (i === vecinos.length - 1 ? ' y ' : ', ')}
          <strong>{v}</strong> ({porcentaje(p[v] ?? 0)})
        </Fragment>
      ))}
      .
    </p>
  )
}

export interface AccionEjemplo {
  etiqueta: string
  alElegir: () => void
}

/**
 * Resultado del nivel (RF-05, RF-09). Orden: cabecera, anillo + sello, avisos, escala, barras, datos,
 * detalle y acciones. Con `nivel` nulo no se inventa ninguno: se explica por qué.
 * La variante `voz` es el bloque compacto dentro del resultado de una grabación.
 */
export function ResultadoNivelVista({
  resultado,
  variante = 'texto',
  tituloRef,
  alPracticar,
  alOtro,
  ejemplo,
}: {
  resultado: ResultadoNivel
  variante?: 'texto' | 'voz'
  tituloRef?: Ref<HTMLHeadingElement>
  alPracticar?: (n: Nivel) => void
  alOtro?: () => void
  /** Acción de «Sin nivel»: probar con un ejemplo de un idioma que el motor sí estima. */
  ejemplo?: AccionEjemplo | null
}) {
  const { idioma, idioma_detectado: detectado, confianza_idioma: confianza } = resultado
  const nivel = resultado.nivel ?? null
  const vecinos = resultado.vecinos ?? []
  const probs = resultado.probabilidades ?? {}
  const avisos = resultado.avisos ?? []
  const codigoIdioma = idioma ?? detectado ?? null
  const nombre = codigoIdioma ? capitalizar(nombreIdioma(codigoIdioma)) : 'No reconocido'
  const pNivel = nivel ? (probs[nivel] ?? 0) : 0
  const enVoz = variante === 'voz'

  const alertaAvisos =
    avisos.length > 0 && nivel ? (
      <Alerta
        tipo="aviso"
        titulo={`Toma este resultado con cautela (${avisos.length} ${avisos.length === 1 ? 'aviso' : 'avisos'})`}
      >
        <ul className="avisos-lista">
          {avisos.map((a, i) => (
            <li key={`${i}-${a}`}>{a}</li>
          ))}
        </ul>
      </Alerta>
    ) : null

  const cabezaNivel = nivel ? (
    <div className="nivel-cabeza">
      <Anillo nivel={nivel} p={pNivel} />
      <div className="nivel-texto">
        <p className="titulo-nivel">
          {enVoz ? 'Nivel estimado del texto transcrito' : 'Nivel estimado'}: {nivel} · {NOMBRE_NIVEL[nivel]}
        </p>
        <Vecinos vecinos={vecinos} p={probs} />
        <AvisoEstimacion variante="sello" />
      </div>
    </div>
  ) : (
    <div className="sin-nivel">
      <span className="burbuja">
        <Icono nombre="globo" grande />
      </span>
      <p className="titulo-nivel sin-nivel-titulo">No pude estimar el nivel de este texto</p>
      {avisos.length > 0 ? (
        avisos.map((a, i) => <p key={`${i}-${a}`}>{a}</p>)
      ) : (
        <p>El motor no pudo estimar el nivel de este texto.</p>
      )}
      <p className="peq suave">
        No es un fallo tuyo: preferimos no darte un nivel inventado. Si el motivo es el idioma, prueba con un
        texto en uno de los idiomas que el motor sí estima.
      </p>
    </div>
  )

  const practicar = nivel && alPracticar && (
    <button type="button" className="boton" onClick={() => alPracticar(nivel)}>
      <Icono nombre="diana" />
      Practicar a nivel {nivel}
    </button>
  )

  if (enVoz) {
    return (
      <>
        <div className="tarjeta tarjeta-plana pila bloque-nivel-voz">
          {cabezaNivel}
          {!nivel && <AvisoEstimacion variante="sello" />}
          {alertaAvisos}
          {nivel && (
            <details className="detalle">
              <summary>
                <Icono nombre="grafico" />
                Ver probabilidad por nivel
              </summary>
              <BarrasProbabilidad probabilidades={probs} nivel={nivel} />
            </details>
          )}
        </div>
        {practicar && <div className="fila">{practicar}</div>}
      </>
    )
  }

  return (
    <section className="tarjeta tarjeta-protagonista pila" aria-label="Resultado del análisis de nivel">
      <div className="fila entre">
        <h2 ref={tituloRef} tabIndex={-1} className="titulo-foco">
          Resultado
        </h2>
        <span className={nivel ? 'etiqueta-peq etiqueta-primario' : 'etiqueta-peq'}>
          <Icono nombre="globo" />
          {codigoIdioma ? `${nombre}${detectado ? ' · detectado' : ''}` : nombre}
        </span>
      </div>

      {cabezaNivel}
      {alertaAvisos}
      <Escala nivel={nivel} vecinos={vecinos} />

      {nivel && (
        <div className="pila-s">
          <h3 className="peq" id="titulo-probabilidades">
            Probabilidad por nivel
          </h3>
          <BarrasProbabilidad probabilidades={probs} nivel={nivel} idTitulo="titulo-probabilidades" />
        </div>
      )}

      <dl className="datos">
        <div>
          <dt>Idioma</dt>
          <dd>
            {nombre}
            {codigoIdioma && (
              <small>
                {detectado
                  ? `detectado${confianza != null ? `, confianza ${porcentaje(confianza)}` : ''}`
                  : 'elegido por ti'}
              </small>
            )}
          </dd>
        </div>
        <div>
          <dt>Palabras</dt>
          <dd className="num">
            {resultado.palabras}
            <small>
              {resultado.palabras <= PALABRAS_MODELO
                ? `de ~${PALABRAS_MODELO} que lee el modelo`
                : `el modelo lee ~${PALABRAS_MODELO}`}
            </small>
          </dd>
        </div>
        <div>
          <dt>Modelo</dt>
          <dd>{resultado.estimador}</dd>
        </div>
      </dl>

      {!nivel && <AvisoEstimacion variante="sello" />}

      {nivel && resultado.nivel_esperado != null && (
        <details className="detalle">
          <summary>
            <Icono nombre="info" />
            Detalle técnico
          </summary>
          <p className="peq suave">
            Nivel esperado (promedio ponderado, A1 = 0 … C2 = 5):{' '}
            <strong className="num">{decimal(resultado.nivel_esperado, 2)}</strong>
            {vecinos.length > 0 && <>. Niveles vecinos: {vecinos.join(', ')}</>}.
          </p>
        </details>
      )}

      <div className="fila">
        {practicar}
        {!nivel && ejemplo && (
          <button type="button" className="boton boton-secundario" onClick={ejemplo.alElegir}>
            <Icono nombre="chispa" />
            {ejemplo.etiqueta}
          </button>
        )}
        {alOtro && (
          <button type="button" className="boton boton-secundario" onClick={alOtro}>
            Analizar otro texto
          </button>
        )}
      </div>
    </section>
  )
}
