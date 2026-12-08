import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Grabador } from './Grabador'

class MediaRecorderFalso {
  static isTypeSupported = (t: string) => t === 'audio/webm'
  state: 'inactive' | 'recording' = 'inactive'
  mimeType: string
  ondataavailable: ((e: { data: Blob }) => void) | null = null
  onstop: (() => void) | null = null
  constructor(_: MediaStream, opciones?: { mimeType?: string }) {
    this.mimeType = opciones?.mimeType ?? ''
  }
  start() {
    this.state = 'recording'
  }
  stop() {
    this.state = 'inactive'
    this.ondataavailable?.({ data: new Blob([new Uint8Array(50)], { type: this.mimeType }) })
    this.onstop?.()
  }
}

describe('Grabador', () => {
  const parar = vi.fn()
  const pedirMicro = vi.fn()

  beforeEach(() => {
    parar.mockReset()
    pedirMicro.mockReset()
    pedirMicro.mockResolvedValue({ getTracks: () => [{ stop: parar }] })
    vi.stubGlobal('MediaRecorder', MediaRecorderFalso)
    Object.defineProperty(navigator, 'mediaDevices', { value: { getUserMedia: pedirMicro }, configurable: true })
    URL.createObjectURL = vi.fn(() => 'blob:falso')
    URL.revokeObjectURL = vi.fn()
  })
  afterEach(() => vi.unstubAllGlobals())

  it('no pide el micrófono hasta pulsar Grabar y entrega un Blob al detener', async () => {
    const alGrabar = vi.fn()
    const u = userEvent.setup()
    render(<Grabador alGrabar={alGrabar} alDescartar={vi.fn()} />)
    expect(pedirMicro).not.toHaveBeenCalled()

    await u.click(screen.getByRole('button', { name: 'Grabar' }))
    expect(pedirMicro).toHaveBeenCalledWith({ audio: true })
    await u.click(await screen.findByRole('button', { name: 'Detener' }))

    expect(alGrabar).toHaveBeenCalledTimes(1)
    const blob = alGrabar.mock.calls[0]?.[0] as Blob
    expect(blob.size).toBe(50)
    expect(blob.type).toBe('audio/webm')
    expect(parar).toHaveBeenCalled() // se suelta el micrófono
    expect(screen.getByLabelText('Tu grabación')).toBeInTheDocument()
  })

  it('explica el permiso denegado en español', async () => {
    pedirMicro.mockRejectedValue(new DOMException('no', 'NotAllowedError'))
    const u = userEvent.setup()
    render(<Grabador alGrabar={vi.fn()} alDescartar={vi.fn()} />)
    await u.click(screen.getByRole('button', { name: 'Grabar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No tengo permiso para usar el micrófono')
    expect(screen.getByRole('button', { name: 'Grabar' })).toBeEnabled()
  })

  it('descartar vuelve al estado inicial y avisa', async () => {
    const alDescartar = vi.fn()
    const u = userEvent.setup()
    render(<Grabador alGrabar={vi.fn()} alDescartar={alDescartar} />)
    await u.click(screen.getByRole('button', { name: 'Grabar' }))
    await u.click(await screen.findByRole('button', { name: 'Detener' }))
    await u.click(screen.getByRole('button', { name: 'Descartar grabación' }))
    expect(alDescartar).toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Grabar' })).toBeInTheDocument()
  })

  it('avisa si el navegador no puede grabar', async () => {
    vi.stubGlobal('MediaRecorder', undefined)
    const u = userEvent.setup()
    render(<Grabador alGrabar={vi.fn()} alDescartar={vi.fn()} />)
    await u.click(screen.getByRole('button', { name: 'Grabar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('no permite grabar audio')
  })
})
