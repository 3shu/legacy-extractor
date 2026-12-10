// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
import { describe, expect, it } from 'vitest'
import { aEdicion, aRegistro, avisosDe, bindsDe, faltaObligatorio, FALTA_OBLIGATORIO, filtrosDe, valoresIniciales } from './logica'
import type { Bloque, Campo } from './tipos'

const campo = (clave: string, o: Partial<Campo> = {}): Campo => ({
  clave, item: `B.${clave}`, etiqueta: clave, tipoDato: 'Char', longitud: 10, obligatorio: false, visible: true,
  soloLectura: false, bd: true, lista: [], lov: null, copiaDe: null, ...o,
})
const bloque = (o: Partial<Bloque> = {}): Bloque => ({
  bloque: 'D', ruta: '/r', operaciones: { insertar: true, actualizar: true, borrar: true }, filtros: [], campos: [],
  lovs: {}, botones: [], ...o,
})

describe('lógica de las pantallas generadas', () => {
  it('binds de una LOV: registro abierto, parámetro y fila del maestro', () => {
    const binds = [
      { param: 'b02_cod', fuente: 'registro' as const, bloque: 'B02', clave: 'cod' },
      { param: 'b01_pol', fuente: 'pantalla' as const, bloque: 'B01', clave: 'pol' },
      { param: 'm_id', fuente: 'bloque' as const, bloque: 'M', clave: 'id' },
    ]
    expect(bindsDe(binds, {}, {}, { cod: 'X' })).toBeNull()
    expect(bindsDe(binds, { b01_pol: '7' }, { M: { id: 3 } }, { cod: 'X' })).toEqual({ b02_cod: 'X', b01_pol: '7', m_id: '3' })
    expect(bindsDe(binds.slice(1, 2), {}, {})).toEqual({ b01_pol: '' })
  })

  it('avisos de la consulta: uno por fila con aviso_', () => {
    expect(avisosDe([{ aviso_: 'No Registrado' }, { a: 1 }, { aviso_: 'No Registrado' }])).toEqual(['No Registrado', 'No Registrado'])
    expect(avisosDe(undefined)).toEqual([])
    expect(avisosDe([{ aviso_: ['A', 'B'] }])).toEqual(['A', 'B'])
  })

  it('filtros: sin fila del maestro o sin parámetro no se consulta', () => {
    const b = bloque({
      filtros: [
        { param: 'm_id', fuente: 'bloque', bloque: 'M', clave: 'id' },
        { param: 'p_cli', fuente: 'pantalla', bloque: 'P', clave: 'cli' },
      ],
    })
    expect(filtrosDe(b, { p_cli: 'X' }, {})).toBeNull()
    expect(filtrosDe(b, {}, { M: { id: 1 } })).toBeNull()
    expect(filtrosDe(b, { p_cli: 'X' }, { M: { id: 1 } })).toEqual({ m_id: '1', p_cli: 'X' })
  })
  it('registro: números, vacíos a null y sin campos calculados', () => {
    const cs = [campo('n', { tipoDato: 'Number' }), campo('t'), campo('calc', { bd: false })]
    expect(aRegistro(cs, { n: '12', t: '', calc: 'x' })).toEqual({ n: 12, t: null })
  })
  it('fecha a aaaa-mm-dd local', () => {
    const f = new Date(2024, 0, 5)
    expect(aEdicion([campo('f', { tipoDato: 'Date' })], { f: f.toISOString() })).toEqual({ f: '2024-01-05' })
  })
  it('obligatorios: FRM-40202', () => {
    const cs = [campo('a', { obligatorio: true }), campo('b')]
    expect(faltaObligatorio(cs, { a: null, b: 'x' })).toBe(FALTA_OBLIGATORIO)
    expect(faltaObligatorio(cs, { a: 'x', b: null })).toBeNull()
  })
  it('alta en el detalle copia la clave del maestro', () => {
    const b = bloque({ campos: [campo('id', { copiaDe: { bloque: 'M', clave: 'id' } })] })
    expect(valoresIniciales(b, { M: { id: 7 } })).toEqual({ id: 7 })
  })
})
