import type { ReactNode } from 'react'

export function Encabezado({
  sobretitulo,
  titulo,
  children,
}: {
  sobretitulo: string
  titulo: string
  children?: ReactNode
}) {
  return (
    <div className="encabezado">
      <span className="sobretitulo">{sobretitulo}</span>
      <h1>{titulo}</h1>
      {children && <p>{children}</p>}
    </div>
  )
}
