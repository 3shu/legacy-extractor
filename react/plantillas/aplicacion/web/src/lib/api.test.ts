import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  BUSINESS_ERRORS,
  SesionExpirada,
  auth,
  describeError,
  pedir,
} from './api'

describe('describeError', () => {
  it('localiza ORA-20xxx por código y conserva el mensaje original', () => {
    BUSINESS_ERRORS[20001] = 'Regla de negocio'
    const e = describeError(new ApiError(409, 20001, 'Original'))
    expect(e).toEqual({ title: 'Regla de negocio (ORA-20001)', original: 'Original' })
  })
  it('código sin traducción: muestra el número', () =>
    expect(describeError(new ApiError(409, 20999, 'x')).title).toBe('ORA-20999'))
  it('restricción de la BD: número ORA con 5 cifras', () =>
    expect(describeError(new ApiError(409, 1, 'x')).title).toBe('ORA-00001'))
  it('403 -> sin permiso', () =>
    expect(describeError(new ApiError(403, undefined, 'x')).title).toBe(
      'Sin permiso para esta operación'
    ))
})

describe('sesión (cuentas de BD)', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('respuesta 401 -> lanza SesionExpirada', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify({ message: 'x' }), { status: 401 }))
    )
    await expect(pedir('/api/x')).rejects.toBeInstanceOf(SesionExpirada)
    await expect(auth.yo()).rejects.toBeInstanceOf(SesionExpirada)
  })

  it('envía la cookie (credentials: include)', async () => {
    const f = vi.fn(
      async (_url: string, _init?: RequestInit) =>
        new Response('[]', { status: 200 })
    )
    vi.stubGlobal('fetch', f)
    await pedir('/api/x')
    expect(f.mock.calls[0][1]).toMatchObject({ credentials: 'include' })
  })

  it('login con credenciales malas -> ApiError 401 con el mensaje de la API (no SesionExpirada)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({ message: 'Usuario o contraseña incorrectos' }),
            { status: 401 }
          )
      )
    )
    const e = await auth.login('X', 'Y').catch((e) => e)
    expect(e).toBeInstanceOf(ApiError)
    expect(e).not.toBeInstanceOf(SesionExpirada)
    expect(e.message).toBe('Usuario o contraseña incorrectos')
  })
})
