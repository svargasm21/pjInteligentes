import { render } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import App from '../App'
import type { EstadoServicio } from '../api/tipos'
import { servidor } from './servidor'

export function usuario() {
  return userEvent.setup()
}

export function conSalud(salud: EstadoServicio) {
  servidor.use(http.get('/api/salud', () => HttpResponse.json(salud)))
}

export function renderApp() {
  return render(<App />)
}
