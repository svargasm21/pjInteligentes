import type { ReactNode } from 'react'

/** Iconos propios (trazo 2 px, rejilla 24×24, `currentColor`), los mismos de las maquetas. */
const ICONOS = {
  casa: (
    <>
      <path d="M3 10.5 12 3l9 7.5" />
      <path d="M5 9.5V20h14V9.5" />
      <path d="M10 20v-6h4v6" />
    </>
  ),
  texto: (
    <>
      <path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z" />
      <path d="M14 3v6h6" />
      <path d="M8 13h8M8 17h5" />
    </>
  ),
  micro: (
    <>
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0" />
      <path d="M12 18v3" />
    </>
  ),
  diana: (
    <>
      <circle cx="12" cy="12" r="9" />
      <circle cx="12" cy="12" r="5" />
      <circle cx="12" cy="12" r="1" />
    </>
  ),
  info: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5" />
      <path d="M12 8h.01" />
    </>
  ),
  escudo: (
    <>
      <path d="M12 3 4 6v6c0 4.5 3.4 8.2 8 9 4.6-.8 8-4.5 8-9V6z" />
      <path d="m9 12 2 2 4-4" />
    </>
  ),
  rayo: <path d="M13 2 4 14h7l-1 8 9-12h-7z" />,
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  cruz: <path d="M6 6l12 12M18 6 6 18" />,
  alerta: (
    <>
      <path d="M10.3 4.2 2.6 18a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z" />
      <path d="M12 10v4" />
      <path d="M12 17h.01" />
    </>
  ),
  reloj: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </>
  ),
  globo: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M3 12h18" />
      <path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18" />
    </>
  ),
  chispa: <path d="M12 3c.6 4.2 2.8 6.4 7 7-4.2.6-6.4 2.8-7 7-.6-4.2-2.8-6.4-7-7 4.2-.6 6.4-2.8 7-7z" />,
  salir: (
    <>
      <path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3" />
      <path d="M10 8l-4 4 4 4" />
      <path d="M6 12h10" />
    </>
  ),
  papelera: (
    <>
      <path d="M4 7h16" />
      <path d="M9 7V4h6v3" />
      <path d="M6 7l1 13h10l1-13" />
    </>
  ),
  subir: (
    <>
      <path d="M12 16V4" />
      <path d="m7 9 5-5 5 5" />
      <path d="M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" />
    </>
  ),
  detener: <rect x="6" y="6" width="12" height="12" rx="2" />,
  flecha: (
    <>
      <path d="M5 12h14" />
      <path d="m13 6 6 6-6 6" />
    </>
  ),
  volver: (
    <>
      <path d="M19 12H5" />
      <path d="m11 6-6 6 6 6" />
    </>
  ),
  candado: (
    <>
      <rect x="5" y="11" width="14" height="10" rx="2" />
      <path d="M8 11V7a4 4 0 0 1 8 0v4" />
    </>
  ),
  ondas: <path d="M3 12h2M7 8v8M11 5v14M15 9v6M19 11v2" />,
  repetir: (
    <>
      <path d="M4 12a8 8 0 0 1 14-5.3L20 9" />
      <path d="M20 4v5h-5" />
      <path d="M20 12a8 8 0 0 1-14 5.3L4 15" />
      <path d="M4 20v-5h5" />
    </>
  ),
  llave: (
    <>
      <circle cx="8" cy="15" r="4" />
      <path d="m11 12 9-9" />
      <path d="m16 7 3 3" />
    </>
  ),
  jugar: <path d="M7 4.5v15l12-7.5z" />,
  pausa: (
    <>
      <path d="M8 5v14" />
      <path d="M16 5v14" />
    </>
  ),
  birrete: (
    <>
      <path d="M2 9 12 4l10 5-10 5z" />
      <path d="M6 11v5c3 2.5 9 2.5 12 0v-5" />
    </>
  ),
  grafico: <path d="M4 20V10M10 20V4M16 20v-7M22 20H2" />,
} satisfies Record<string, ReactNode>

export type NombreIcono = keyof typeof ICONOS

/** Icono decorativo (`aria-hidden`). Si es el único contenido de un botón, el botón lleva `aria-label`. */
export function Icono({
  nombre,
  grande = false,
  relleno = false,
}: {
  nombre: NombreIcono
  grande?: boolean
  /** Rellena la forma (reproducir, detener). */
  relleno?: boolean
}) {
  return (
    <svg
      className={grande ? 'icono icono-l' : 'icono'}
      viewBox="0 0 24 24"
      aria-hidden="true"
      focusable="false"
      style={relleno ? { fill: 'currentColor' } : undefined}
    >
      {ICONOS[nombre]}
    </svg>
  )
}

/** Símbolo del logotipo: dos bloques unidos por un arco ("cerrar la brecha"). */
export function Simbolo({ tamano = 30 }: { tamano?: number }) {
  return (
    <svg width={tamano} height={tamano} viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <rect x="2" y="13" width="11" height="16" rx="3.5" className="logo-bloque" />
      <rect x="19" y="7" width="11" height="22" rx="3.5" className="logo-bloque" />
      <path d="M7.5 12C9 3.5 21.5 1.5 24.5 6.5" className="logo-arco" />
    </svg>
  )
}

/** Logotipo con la palabra "gapwise" en minúsculas. */
export function Logo() {
  return (
    <>
      <Simbolo />
      gapwise
    </>
  )
}
