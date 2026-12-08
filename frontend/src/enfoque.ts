/**
 * Lleva el foco a un título de resultado y, si queda fuera de la ventana (móvil), se desplaza hasta él
 * con suavidad (sin animación si el usuario pidió movimiento reducido).
 */
export function llevarA(el: HTMLElement | null): void {
  if (!el) return
  const reducido = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  const r = el.getBoundingClientRect()
  const fuera = r.top < 0 || r.top > window.innerHeight * 0.75
  if (fuera) el.scrollIntoView?.({ behavior: reducido ? 'auto' : 'smooth', block: 'start' })
  el.focus({ preventScroll: true })
}
