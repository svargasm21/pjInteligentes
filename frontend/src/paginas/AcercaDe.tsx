import { Alerta } from '../componentes/Alerta'
import { Encabezado } from '../componentes/Encabezado'
import { Icono } from '../componentes/Icono'

export const DESCRIPCION_JURADO =
  'Gapwise es un proyecto que estima el nivel de idioma (de A1 a C2, según el Marco Común Europeo) de un texto o de una grabación de voz, en inglés, español, alemán, francés, portugués e italiano. Esta demo también mide la fluidez al hablar (pausas, velocidad y muletillas) y genera ejercicios de práctica en inglés sobre una a tres debilidades que elijas. Se construyó con un clasificador de tipo transformer para el nivel, Whisper para pasar la voz a texto y un modelo de lenguaje (Qwen3) para crear los ejercicios. Su límite principal: estima el nivel del texto, no certifica el nivel de una persona; en los textos de prueba de los seis idiomas, el clasificador acierta el nivel exacto en el 69,9 % y a ±1 nivel en el 96,4 %.'

const CIFRAS = [
  { nombre: 'Exactitud', valor: '69,9 %', externo: '35,4 %' },
  { nombre: 'Exactitud a ±1 nivel', valor: '96,4 %', externo: '84,3 %' },
  { nombre: 'F1 macro', valor: '68,2 %', externo: '27,8 %' },
  { nombre: 'QWK (×100)', valor: '87,9', externo: '49,1' },
] as const

export function AcercaDe({ alEntrar }: { alEntrar?: () => void }) {
  return (
    <div className="pagina-vista acerca">
      <Encabezado sobretitulo="Proyecto académico" titulo="Acerca de Gapwise" />

      <section className="tarjeta tarjeta-protagonista jurado pila" aria-labelledby="para-jurado">
        <div className="tarjeta-titulo" style={{ margin: 0 }}>
          <span className="burbuja">
            <Icono nombre="birrete" />
          </span>
          <h2 id="para-jurado">Para el jurado</h2>
        </div>
        <p>{DESCRIPCION_JURADO}</p>
      </section>

      <section className="pila" aria-labelledby="validez">
        <div className="encabezado">
          <h2 id="validez">Qué tan fiable es</h2>
          <p>
            Cifras del clasificador multilingüe (XLM-R) en 2.575 textos de prueba de los seis idiomas. En inglés, el
            QWK es 82,5.
          </p>
        </div>
        <div className="cifras">
          {CIFRAS.map((c) => (
            <div key={c.nombre} className="cifra">
              <span className="valor num">{c.valor}</span>
              <span className="nombre">{c.nombre}</span>
              <span className="ic">En fuentes no vistas: {c.externo}</span>
            </div>
          ))}
        </div>
        <Alerta tipo="aviso" titulo="En uso real, las cifras bajan">
          En un test externo, con textos de fuentes que el modelo no vio: exactitud 35,4 %, 84,3 % a ±1 nivel y QWK
          49,1. Es la referencia más cercana al uso real.
        </Alerta>
        <p className="peq suave">
          El motor solo estima el nivel en los idiomas que tenga cargados; si el idioma no está admitido, verás un
          aviso y ningún nivel.
        </p>
        <details className="detalle">
          <summary>
            <Icono nombre="grafico" />
            Ver tabla de resultados
          </summary>
          <table className="tabla">
            <caption>Resultados del clasificador</caption>
            <thead>
              <tr>
                <th scope="col">Métrica</th>
                <th scope="col">Test</th>
                <th scope="col">Test externo</th>
              </tr>
            </thead>
            <tbody>
              {CIFRAS.map((c) => (
                <tr key={c.nombre}>
                  <th scope="row">{c.nombre}</th>
                  <td>{c.valor}</td>
                  <td>{c.externo}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </section>

      <section className="pila" aria-labelledby="como">
        <h2 id="como">Cómo funciona</h2>
        <ol className="tuberia">
          <li className="tarjeta">
            <span className="burbuja">
              <Icono nombre="texto" />
            </span>
            <h3>Nivel del texto</h3>
            <p className="peq suave">
              Un clasificador transformer (XLM-R multilingüe) estima la probabilidad
              de cada nivel A1–C2.
            </p>
          </li>
          <li className="tarjeta">
            <span className="burbuja burbuja-acento">
              <Icono nombre="micro" />
            </span>
            <h3>Voz y fluidez</h3>
            <p className="peq suave">
              Whisper transcribe la grabación; medimos palabras por minuto, pausas de más de 0,5 s y muletillas.
            </p>
          </li>
          <li className="tarjeta">
            <span className="burbuja burbuja-exito">
              <Icono nombre="diana" />
            </span>
            <h3>Práctica</h3>
            <p className="peq suave">
              Un modelo de lenguaje (Qwen3) escribe ejercicios de inglés sobre los temas que elijas y se corrigen al
              momento.
            </p>
          </li>
        </ol>
      </section>

      <div className="rejilla-2">
        <section className="tarjeta tarjeta-plana" aria-labelledby="privacidad-acerca">
          <div className="tarjeta-titulo">
            <span className="burbuja burbuja-exito">
              <Icono nombre="escudo" />
            </span>
            <h2 id="privacidad-acerca">Privacidad</h2>
          </div>
          <ul className="lista-check">
            {[
              'Tu texto y tu audio viajan a un motor de IA externo solo para procesarse.',
              'El audio se borra después de transcribirlo; no se conserva ninguna grabación.',
              'Esta página no guarda datos en tu navegador.',
              'El acceso es por código, para uso académico y de demostración.',
            ].map((t) => (
              <li key={t}>
                <Icono nombre="check" />
                {t}
              </li>
            ))}
          </ul>
        </section>
        <section className="tarjeta tarjeta-plana" aria-labelledby="licencias">
          <div className="tarjeta-titulo">
            <span className="burbuja">
              <Icono nombre="info" />
            </span>
            <h2 id="licencias">Licencias y datos</h2>
          </div>
          <ul className="lista-check">
            {[
              'Transcripción con Whisper (licencia MIT).',
              'Los textos de ejemplo son propios. No se incluyen datos del corpus FCE, de uso no comercial.',
              'El nivel es una estimación del texto, no una certificación de la persona.',
            ].map((t) => (
              <li key={t}>
                <Icono nombre="check" />
                {t}
              </li>
            ))}
          </ul>
        </section>
      </div>

      {alEntrar && (
        <div className="fila">
          <button type="button" className="boton" onClick={alEntrar}>
            <Icono nombre="candado" />
            Entrar con código
          </button>
        </div>
      )}
    </div>
  )
}
