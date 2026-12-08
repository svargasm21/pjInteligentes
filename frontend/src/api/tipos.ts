import type { components } from './esquema'

type Esq = components['schemas']

export type Nivel = NonNullable<Esq['ResultadoNivel']['nivel']>
export type CodigoIdioma = NonNullable<Esq['ResultadoNivel']['idioma']>
export type Categoria = Esq['SolicitudPractica']['categorias'][number]
export type ModoPractica = NonNullable<Esq['SolicitudPractica']['modo']>
export type ResultadoNivel = Esq['ResultadoNivel']
export type ResultadoVoz = Esq['ResultadoVoz']
export type EstadoServicio = Esq['EstadoServicio']
export type EstadoTrabajo = Esq['EstadoTrabajo']
export type TrabajoCreado = Esq['TrabajoCreado']
export type Practica = Esq['Practica']
export type Ejercicio = Esq['Ejercicio']
export type Resultado = Esq['Resultado']
export type IdiomaInfo = Esq['IdiomaInfo']
export type CategoriaInfo = Esq['CategoriaInfo']
export type TextoEjemplo = Esq['TextoEjemplo']
export type ErrorApi = Esq['ErrorApi']
export type EstadoSesion = Esq['EstadoSesion']

export const NIVELES: readonly Nivel[] = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']

export const AVISO_ESTIMACION =
  'Es una estimación del nivel del texto, no certifica el nivel de una persona.'
export const AVISO_AUDIO = 'El audio se borra después de transcribirlo.'
