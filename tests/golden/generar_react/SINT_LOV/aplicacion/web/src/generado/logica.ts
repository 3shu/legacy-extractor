// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
import type { Alerta, Bloque, Campo, Fila, Filtro } from './tipos'

// SUPUESTO: textos de Forms 12.2.1.4 en inglés; se confirman en el Forms de la VM (PRUEBAS.md).
export const FALTA_OBLIGATORIO = 'FRM-40202: Field must be entered.'
export const GUARDADO = 'FRM-40400: Transaction complete: 1 records applied and saved.'

const esFecha = (c: Campo) => (c.tipoDato ?? '').toLowerCase().startsWith('date')
const esNumero = (c: Campo) => (c.tipoDato ?? '').toLowerCase() === 'number'

/** Valores de los filtros del bloque, o null si falta la fila del maestro o los parámetros (no se consulta). */
export function filtrosDe(
  b: Bloque,
  params: Record<string, string>,
  seleccion: Record<string, Fila | undefined>
): Record<string, string> | null {
  const r: Record<string, string> = {}
  for (const f of b.filtros) {
    if (f.fuente === 'bloque') {
      const fila = seleccion[f.bloque]
      if (!fila) return null
      r[f.param] = fila[f.clave] == null ? '' : String(fila[f.clave])
    } else if (f.fuente === 'pantalla') {
      if (!params[f.param]) return null
      r[f.param] = params[f.param]
    }
  }
  return r
}

/** Valores de los binds de una LOV, o null si falta la fila elegida de un maestro. Un parámetro o campo vacío va
 *  vacío (la API lo pasa como null y la LOV no trae filas, como Forms). */
export function bindsDe(
  binds: Filtro[],
  params: Record<string, string>,
  seleccion: Record<string, Fila | undefined>,
  ed: Record<string, string> = {}
): Record<string, string> | null {
  const r: Record<string, string> = {}
  for (const f of binds) {
    if (f.fuente === 'registro') r[f.param] = ed[f.clave] ?? ''
    else if (f.fuente === 'pantalla') r[f.param] = params[f.param] ?? ''
    else if (f.fuente === 'bloque') {
      const fila = seleccion[f.bloque]
      if (!fila) return null
      r[f.param] = fila[f.clave] == null ? '' : String(fila[f.clave])
    }
  }
  return r
}

/** Fila de la API → valores de los campos del modal (texto). Fechas en aaaa-mm-dd, hora local. */
export function aEdicion(campos: Campo[], fila: Fila | null): Record<string, string> {
  const r: Record<string, string> = {}
  for (const c of campos) {
    const v = fila?.[c.clave]
    if (v == null) r[c.clave] = ''
    else if (esFecha(c)) {
      const d = new Date(String(v))
      r[c.clave] = isNaN(d.getTime())
        ? String(v)
        : `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
    } else r[c.clave] = String(v)
  }
  return r
}

/** Valores del modal → registro para la API (solo columnas de la tabla; vacío = null). */
export function aRegistro(campos: Campo[], ed: Record<string, string>): Fila {
  const r: Fila = {}
  for (const c of campos) {
    if (!c.bd) continue
    const v = ed[c.clave] ?? ''
    r[c.clave] = v.trim() === '' ? null : esNumero(c) ? Number(v) : v
  }
  return r
}

/** Origen: Required del .fmb (Forms no deja guardar: FRM-40202). */
export function faltaObligatorio(campos: Campo[], registro: Fila): string | null {
  return campos.some((c) => c.bd && c.obligatorio && (registro[c.clave] == null || registro[c.clave] === ''))
    ? FALTA_OBLIGATORIO
    : null
}

/** Alerta del Forms (modal) en una regla de manual/: `alerta('texto')`; un texto suelto es un MESSAGE. */
export const alerta = (texto: string): Alerta => ({ alerta: texto })

/** Avisos de la consulta: `aviso_` (texto o lista) que pone manual/ en una fila (alertas de un POST-QUERY), en orden. */
export function avisosDe(filas: Fila[] | undefined): string[] {
  return (filas ?? []).flatMap((f) => (Array.isArray(f.aviso_) ? f.aviso_.map(String) : f.aviso_ ? [String(f.aviso_)] : []))
}

/** Registro nuevo: copia del maestro (Copy Value From Item). */
export function valoresIniciales(b: Bloque, seleccion: Record<string, Fila | undefined>): Fila {
  const r: Fila = {}
  for (const c of b.campos) if (c.copiaDe) r[c.clave] = seleccion[c.copiaDe.bloque]?.[c.copiaDe.clave] ?? null
  return r
}
