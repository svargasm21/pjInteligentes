import { Alerta } from './Alerta'

export function ListaAvisos({ avisos, titulo = 'Avisos' }: { avisos: string[]; titulo?: string }) {
  if (avisos.length === 0) return null
  return (
    <Alerta tipo="aviso" titulo={titulo}>
      <ul className="avisos-lista">
        {avisos.map((a, i) => (
          <li key={`${i}-${a}`}>{a}</li>
        ))}
      </ul>
    </Alerta>
  )
}
