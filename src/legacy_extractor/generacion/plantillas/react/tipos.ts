// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
// Definición neutral de una pantalla generada (sale de plan/<FORM>.json) y ganchos de manual/.

export type Fila = Record<string, unknown>

export type Campo = {
  clave: string
  item: string
  etiqueta: string
  tipoDato: string | null
  longitud: number | null
  obligatorio: boolean
  visible: boolean
  soloLectura: boolean
  /** Columna de la tabla: false = valor calculado (lookup) o de código. */
  bd: boolean
  lista: { etiqueta: string; valor: string | null }[]
  lov: string | null
  /** Ítem del maestro del que copia su valor al crear (Copy Value From Item). */
  copiaDe: { bloque: string; clave: string } | null
}

export type Filtro = {
  param: string
  /** bloque: fila elegida de otro bloque · pantalla: parámetro de la pantalla · desconocido: queda en null. */
  fuente: 'bloque' | 'pantalla' | 'desconocido'
  bloque: string
  clave: string
}

export type Bloque = {
  bloque: string
  ruta: string
  operaciones: { insertar: boolean; actualizar: boolean; borrar: boolean }
  filtros: Filtro[]
  campos: Campo[]
  lovs: Record<string, { ruta: string; retorno: Record<string, string> }>
}

export type Parametro = { param: string; etiqueta: string; tipoDato: string | null; longitud: number | null }

export type Definicion = { formulario: string; titulo: string; parametros: Parametro[]; bloques: Bloque[] }

/** Ganchos de la web (manual/<form>/reglas.ts). validar: mensaje de error o null antes de guardar. */
export type ReglasWeb = { validar?: Partial<Record<string, (registro: Fila) => string | null>> }
