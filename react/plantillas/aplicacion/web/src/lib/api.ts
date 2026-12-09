// Cliente de la API NestJS. La URL base sale de VITE_API_URL.
// Cada formulario migrado agrega aquí (o en features/<mod>/<form>/api.ts) sus tipos y llamadas con `pedir`.

const BASE = (import.meta.env.VITE_API_URL ?? 'http://localhost:3100').replace(
  /\/$/,
  ''
)

/** Error HTTP de la API. `code` = número ORA en 409: negocio (20000..20999) o restricción (1, 2292...). */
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
export async function pedir<T>(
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
    const msg = Array.isArray(body?.message)
      ? body.message.join('; ')
      : body?.message
    if (res.status === 401 && sesion)
      throw new SesionExpirada(msg ?? res.statusText)
    throw new ApiError(res.status, body?.code, msg ?? res.statusText)
  }
  return body as T
}

export const json = (method: string, data: unknown): RequestInit => ({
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

// Títulos en español por código ORA-20xxx de los paquetes/triggers del cliente; el mensaje original de
// Oracle se muestra debajo, sin modificar. La skill agrega una entrada por RAISE_APPLICATION_ERROR.
export const BUSINESS_ERRORS: Record<number, string> = {}

/** Título en español + mensaje original para mostrar un error. */
export function describeError(err: unknown): {
  title: string
  original: string
} {
  if (!(err instanceof ApiError))
    return { title: 'Error inesperado', original: String(err) }
  if (err instanceof SesionExpirada)
    return { title: 'Sesión caducada', original: err.original }
  if (err.code && BUSINESS_ERRORS[err.code])
    return {
      title: `${BUSINESS_ERRORS[err.code]} (ORA-${String(err.code).padStart(5, '0')})`,
      original: err.original,
    }
  if (err.code)
    return {
      title: `ORA-${String(err.code).padStart(5, '0')}`,
      original: err.original,
    }
  if (err.status === 403)
    return { title: 'Sin permiso para esta operación', original: err.original }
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
