import { EstadoMotor } from '../componentes/EstadoMotor'
import { Encabezado } from '../componentes/Encabezado'
import { Icono } from '../componentes/Icono'
import type { NombreIcono } from '../componentes/Icono'
import { useSalud } from '../hooks/useSalud'
import type { Funcion } from '../hooks/useSalud'
import type { ReactNode } from 'react'
import type { Pagina } from '../App'

interface Actividad {
  pagina: Pagina
  funcion: Funcion
  icono: NombreIcono
  burbuja: string
  titulo: string
  texto: string
  etiquetas: string[]
}

const ACTIVIDADES: Actividad[] = [
  {
    pagina: 'texto',
    funcion: 'texto',
    icono: 'texto',
    burbuja: 'burbuja',
    titulo: 'Analizar un texto',
    texto: 'Pega un párrafo y recibe tu nivel A1–C2 con la probabilidad de cada nivel.',
    etiquetas: ['6 idiomas', '~5 s'],
  },
  {
    pagina: 'voz',
    funcion: 'voz',
    icono: 'micro',
    burbuja: 'burbuja burbuja-acento',
    titulo: 'Analizar tu voz',
    texto: 'Habla hasta 2 minutos: transcripción, fluidez (pausas, velocidad, muletillas) y nivel.',
    etiquetas: ['Hasta 2 min', 'El audio se borra'],
  },
  {
    pagina: 'practica',
    funcion: 'practica',
    icono: 'diana',
    burbuja: 'burbuja burbuja-exito',
    titulo: 'Practicar por tema',
    texto: 'Elige de 1 a 3 temas de inglés y recibe ejercicios corregidos al momento.',
    etiquetas: ['Inglés', '~1–2 min'],
  },
]

function Enlace({
  pagina,
  irA,
  className,
  children,
}: {
  pagina: Pagina
  irA: (p: Pagina) => void
  className: string
  children: ReactNode
}) {
  return (
    <a
      className={className}
      href={`#${pagina}`}
      onClick={(ev) => {
        ev.preventDefault()
        irA(pagina)
      }}
    >
      {children}
    </a>
  )
}

export function Inicio({ irA }: { irA: (p: Pagina) => void }) {
  const { salud } = useSalud()
  return (
    <div className="pagina-vista">
      <Encabezado sobretitulo="Tu laboratorio de idiomas" titulo="¿Qué quieres hacer hoy?">
        Estima el nivel MCER de un texto o de tu voz en seis idiomas y practica en inglés los temas que te cuestan.
      </Encabezado>

      <EstadoMotor />

      <section aria-labelledby="que-hacer" className="pila">
        <h2 id="que-hacer" className="solo-lector">
          Elige una actividad
        </h2>
        <div className="rejilla-3">
          {ACTIVIDADES.map((a) => (
            <Enlace key={a.pagina} pagina={a.pagina} irA={irA} className="tarjeta acceso">
              <span className={a.burbuja}>
                <Icono nombre={a.icono} grande />
              </span>
              <h3>
                {a.titulo} <Icono nombre="flecha" />
              </h3>
              <p>{a.texto}</p>
              <span className="fila">
                {a.etiquetas.map((e) => (
                  <span key={e} className="etiqueta-peq">
                    {e}
                  </span>
                ))}
                {salud && !salud.funciones[a.funcion] && (
                  <span className="etiqueta-peq etiqueta-aviso">
                    <Icono nombre="rayo" />
                    Necesita el motor
                  </span>
                )}
              </span>
            </Enlace>
          ))}
        </div>
      </section>

      <div className="rejilla-2">
        <section className="tarjeta tarjeta-plana" aria-labelledby="privacidad">
          <div className="tarjeta-titulo">
            <span className="burbuja burbuja-exito">
              <Icono nombre="escudo" />
            </span>
            <h2 id="privacidad">Tu privacidad</h2>
          </div>
          <ul className="lista-check">
            <li>
              <Icono nombre="check" />
              Tu texto y tu audio se envían a un motor de IA externo solo para analizarlos.
            </li>
            <li>
              <Icono nombre="check" />
              No se guardan: el audio se borra después de transcribirlo y el navegador no almacena nada.
            </li>
            <li>
              <Icono nombre="check" />
              El nivel es una estimación del texto; no certifica el nivel de una persona.
            </li>
          </ul>
        </section>
        <Enlace pagina="acerca" irA={irA} className="tarjeta tarjeta-plana acceso">
          <span className="burbuja">
            <Icono nombre="birrete" grande />
          </span>
          <h3>
            ¿Eres del jurado? <Icono nombre="flecha" />
          </h3>
          <p>
            Qué hace Gapwise, cómo se construyó y qué tan fiable es: 69,9 % de acierto exacto y 96,4 % a ±1 nivel en
            el test de seis idiomas.
          </p>
        </Enlace>
      </div>
    </div>
  )
}
