// Cliente tipado de la API NestJS de ORDERS (mismo contrato que OrdersController.cs).
// La URL base sale de VITE_API_URL (archivo .env de la raíz).

export type Order = {
  orderId: number
  orderData: string | null // 'YYYY-MM-DDTHH:MM:SS', fecha local sin zona (columna DATE)
  customerId: number | null
  employeeId: number | null
  totalAmount: number | null
  tableNumber: number | null
  orderType: string | null
  discount: number | null
  finalAmount: number | null
  statues: string | null // nombre de columna original (STATUES)
  items: OrderItem[]
}

export type OrderItem = {
  itemId: number | null
  orderIdFk?: number | null
  productIdFk: number | null
  quantity: number | null
  unitPrice: number | null
  totalPrice: number | null
}

export type Totals = {
  subtotal: number
  discount: number
  gst: number
  qst: number
  total: number
}

export type TargetStatus = 'Confirmed' | 'Ready' | 'Paid' | 'Cancelled'

const BASE = (import.meta.env.VITE_API_URL ?? 'http://localhost:3100').replace(
  /\/$/,
  ''
)

/** Error HTTP de la API. `code` = 20001..20006 en errores de negocio de Oracle. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: number | undefined,
    readonly original: string
  ) {
    super(original)
  }
}

/** 401 fuera del login: la sesión no existe o caducó (API reiniciada, inactividad). El layout vuelve a /login. */
export class SesionExpirada extends ApiError {
  constructor(original: string) {
    super(401, undefined, original)
  }
}

export type Usuario = { usuario: string; roles: string[] }

/** fetch con la cookie de sesión (credentials: include). sesion=false: un 401 es un ApiError (login). */
async function pedir<T>(
  ruta: string,
  init?: RequestInit,
  sesion = true
): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${BASE}${ruta}`, {
      ...init,
      credentials: 'include',
      headers: init?.body ? { 'Content-Type': 'application/json' } : undefined,
    })
  } catch {
    throw new ApiError(
      0,
      undefined,
      `No se pudo conectar con la API en ${BASE}`
    )
  }
  const body = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) {
    // 409 de negocio: { code, message }; bloqueo de borrado: { success: false, message }.
    const msg = Array.isArray(body?.message)
      ? body.message.join('; ')
      : body?.message
    if (res.status === 401 && sesion)
      throw new SesionExpirada(msg ?? res.statusText)
    throw new ApiError(res.status, body?.code, msg ?? res.statusText)
  }
  return body as T
}

const call = <T>(path: string, init?: RequestInit) =>
  pedir<T>(`/api/orders${path}`, init)

const json = (method: string, data: unknown): RequestInit => ({
  method,
  body: JSON.stringify(data),
})

/** Cuentas de BD: cada persona entra con su usuario de Oracle (como en Forms). */
export const auth = {
  login: (usuario: string, contrasena: string) =>
    pedir<Usuario>(
      '/api/auth/login',
      json('POST', { usuario, contrasena }),
      false
    ),
  logout: () => pedir<null>('/api/auth/logout', { method: 'POST' }, false),
  yo: () => pedir<Usuario>('/api/auth/yo'),
}

export const api = {
  list: () => call<Order[]>(''),
  get: (id: number) => call<Order>(`/${id}`),
  /** Origen: COMMIT_FORM. Maestro + líneas en una transacción; orderId 0 = alta; items null = no tocar líneas. */
  commit: (order: Partial<Order>, items: OrderItem[] | null) =>
    call<{ success: boolean; order: Order }>(
      '/commit',
      json('POST', { order, items })
    ),
  remove: (id: number) =>
    call<{ success: boolean }>(`/${id}`, { method: 'DELETE' }),
  /** Origen: WHEN-VALIDATE-ITEM (PRODUCT_ID_FK) -> pkg_pricing.line_unit_price. */
  price: (productId: number) =>
    call<{ productId: number; unitPrice: number }>(`/price/${productId}`),
  /** Origen: CTRL.TOTALS_BTN -> pkg_pricing.order_totals. */
  totals: (id: number) => call<Totals>(`/${id}/totals`),
  /** Origen: CTRL.CONFIRM/READY/PAY/CANCEL_BTN -> pkg_orders.set_status. */
  setStatus: (
    id: number,
    status: TargetStatus,
    extra?: { reason?: string; payMethod?: string }
  ) =>
    call<{ success: boolean; order: Order }>(
      `/${id}/status`,
      json('POST', { status, ...extra })
    ),
}

// Los mensajes de Oracle están fijos en inglés a propósito; se localizan por código
// y el mensaje original se muestra debajo, sin modificar.
const BUSINESS_ERRORS: Record<number, string> = {
  20001: 'Stock insuficiente',
  20002: 'Transición de estado no válida',
  20003: 'Falta el motivo de cancelación',
  20004: 'Las líneas solo se pueden modificar con la orden en estado Open',
  20005: 'Producto desconocido',
  20006: 'Orden desconocida',
}

/** Título en español + mensaje original para mostrar un error. */
export function describeError(err: unknown): {
  title: string
  original: string
} {
  if (!(err instanceof ApiError))
    return { title: 'Error inesperado', original: String(err) }
  if (err instanceof SesionExpirada)
    return { title: 'Sesión caducada', original: err.original }
  if (err.status === 403)
    return { title: 'Sin permiso para esta operación', original: err.original }
  if (err.code && BUSINESS_ERRORS[err.code])
    return {
      title: `${BUSINESS_ERRORS[err.code]} (ORA-${err.code})`,
      original: err.original,
    }
  // Origen: ON-CHECK-DELETE-MASTER (ORDERS.fmb), reimplementado en la API.
  if (err.status === 409)
    return {
      title: 'No se puede borrar una orden que tiene líneas',
      original: err.original,
    }
  if (err.status === 0)
    return { title: 'API no disponible', original: err.original }
  if (err.status === 404)
    return { title: 'No encontrado', original: err.original }
  if (err.status === 400)
    return { title: 'Datos no válidos', original: err.original }
  return {
    title: `Error del servidor (HTTP ${err.status})`,
    original: err.original,
  }
}

/**
 * Origen: ORDERS.fmb, WHEN-VALIDATE-ITEM (ORDER_ITEMS.QUANTITY):
 *   :ORDER_ITEMS.TOTAL_PRICE := nvl(:ORDER_ITEMS.QUANTITY,0) * nvl(:ORDER_ITEMS.UNIT_PRICE,0);
 * Solo para mostrar en la grilla; la API lo recalcula al guardar (fuente de verdad).
 */
export function lineTotal(
  quantity?: number | null,
  unitPrice?: number | null
): number {
  return (quantity ?? 0) * (unitPrice ?? 0)
}

/** Etiquetas en español de los valores guardados en la BD (los valores no se traducen). */
export const STATUS_LABELS: Record<string, string> = {
  Open: 'Abierta',
  Confirmed: 'Confirmada',
  Ready: 'Lista',
  Paid: 'Pagada',
  Cancelled: 'Cancelada',
}

export const ORDER_TYPE_LABELS: Record<string, string> = {
  'Dine-in': 'En el local',
  Takeaway: 'Para llevar',
  Delivery: 'A domicilio',
}

export const PAY_METHODS: Record<string, string> = {
  Cash: 'Efectivo',
  Card: 'Tarjeta',
  Online: 'En línea',
}

export const money = (n?: number | null) =>
  n == null
    ? ''
    : n.toLocaleString('es', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
