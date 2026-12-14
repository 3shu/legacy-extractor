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
  /** bloque: fila elegida de otro bloque · pantalla: parámetro de la pantalla · registro: campo del registro
   *  abierto (binds de una LOV) · desconocido: queda en null. */
  fuente: 'bloque' | 'pantalla' | 'registro' | 'desconocido'
  bloque: string
  clave: string
}

export type Bloque = {
  bloque: string
  ruta: string
  operaciones: { insertar: boolean; actualizar: boolean; borrar: boolean }
  filtros: Filtro[]
  campos: Campo[]
  lovs: Record<string, Lov>
  /** Botones del bloque (etiqueta tal cual); se muestran en el modal si manual/ define su acción. */
  botones: { item: string; etiqueta: string }[]
}

/** Lista de valores: retorno = columna → clave del campo (o parámetro) que recibe su valor. */
export type Lov = { ruta: string; retorno: Record<string, string>; binds: Filtro[] }

export type Parametro = { param: string; etiqueta: string; tipoDato: string | null; longitud: number | null; lov: Lov | null }

export type Definicion = { formulario: string; titulo: string; parametros: Parametro[]; bloques: Bloque[] }

/** Resultado de un botón: registro a guardar (PUT/POST del bloque) y mensaje; null = ya lo resolvió la acción. */
export type ResultadoBoton = { guardar: Fila; mensaje?: string | null } | null

/** Ganchos de la web (manual/<form>/reglas.ts). Claves: bloque (validar, mensajeGuardado) o BLOQUE.ITEM. */
/** SHOW_ALERT del Forms (ALERTA, FR_SHOW_ALERTA): ventana modal con Aceptar. Un texto suelto es un MESSAGE (aviso). */
export type Alerta = { alerta: string }
export type Mensaje = string | Alerta

export type ReglasWeb = {
  /** Antes de guardar (KEY-COMMIT, WHEN-VALIDATE-RECORD): mensaje de error o null. */
  validar?: Partial<Record<string, (registro: Fila) => Mensaje | null>>
  /** WHEN-VALIDATE-ITEM, al salir del campo: mensaje de error (sin mensaje = solo valores a poner) o null. */
  validarItem?: Partial<
    Record<string, (ed: Record<string, string>) => Promise<{ mensaje?: Mensaje; valores?: Record<string, string> } | null>>
  >
  /** Criterio de la pantalla (clave = `param` del criterio, p. ej. b0_ccodcli): valor con el que se consulta. */
  parametros?: Partial<Record<string, (valor: string) => string>>
  /** MESSAGE (o alerta) cuando la consulta del bloque (clave = bloque) no trae filas. */
  sinFilas?: Partial<Record<string, Mensaje>>
  /** WHEN-BUTTON-PRESSED: qué guardar con el registro abierto. */
  botones?: Partial<Record<string, (registro: Fila) => ResultadoBoton | Promise<ResultadoBoton>>>
  /** Etiqueta que el Forms pinta fuera del ítem (cabecera de columna, otro ítem). */
  etiquetas?: Partial<Record<string, string>>
  /** Mensaje tras guardar en lugar de FRM-40400 (rutina de commit del cliente); null = sin mensaje. */
  mensajeGuardado?: Partial<Record<string, string | null>>
}
