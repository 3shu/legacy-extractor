// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
import { describe, expect, it } from 'vitest'
import { faltaObligatorio } from '@/generado/logica'
import { definicion } from './definicion'

describe('SINT_GEN (generado)', () => {
  it('bloques y rutas de la API', () =>
    expect(definicion.bloques.map((b) => b.ruta)).toEqual(["/api/mod-sint-gen/sint-gen/b01", "/api/mod-sint-gen/sint-gen/b02"]))
  it('B01: obligatorios del .fmb (FRM-40202)', () => {
    const b = definicion.bloques.find((x) => x.bloque === 'B01')!
    expect(b.campos.filter((c) => c.bd && c.obligatorio).map((c) => c.clave)).toEqual(["codcli"])
    expect(faltaObligatorio(b.campos, {})).not.toBeNull()
  })
  it('B02: obligatorios del .fmb (FRM-40202)', () => {
    const b = definicion.bloques.find((x) => x.bloque === 'B02')!
    expect(b.campos.filter((c) => c.bd && c.obligatorio).map((c) => c.clave)).toEqual(["numpol"])
    expect(faltaObligatorio(b.campos, {})).not.toBeNull()
  })
})
