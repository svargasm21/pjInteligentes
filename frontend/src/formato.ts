/** 0–1 → "12,5 %" (coma decimal, RNF-10). */
export function porcentaje(p: number): string {
  return `${(p * 100).toFixed(1).replace('.', ',')} %`
}

export function decimal(n: number, cifras = 1): string {
  return n.toFixed(cifras).replace('.', ',')
}

export function mmss(segundos: number): string {
  const s = Math.max(0, Math.floor(segundos))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
