import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  SesionExpirada,
  api,
  auth,
  describeError,
  lineTotal,
} from './api'

describe('lineTotal (WHEN-VALIDATE-ITEM: nvl(qty,0)*nvl(price,0))', () => {
  it('multiplica cantidad por precio', () =>
    expect(lineTotal(3, 2.5)).toBe(7.5))
  it('null o ausente cuenta como 0', () => {
    expect(lineTotal(null, 4)).toBe(0)
    expect(lineTotal(2, null)).toBe(0)
    expect(lineTotal(undefined, undefined)).toBe(0)
  })
})

describe('describeError', () => {
  it('localiza ORA-2000x por código y conserva el mensaje original', () => {
    const e = describeError(
      new ApiError(409, 20002, 'Invalid status transition: "Paid" -> "Ready"')
    )
    expect(e.title).toBe('Transición de estado no válida (ORA-20002)')
    expect(e.original).toBe('Invalid status transition: "Paid" -> "Ready"')
  })
  it('409 sin código = bloqueo de borrado con el mensaje exacto del .fmb', () => {
    const msg =
      'Cannot delete master record when matching detail records exist.'
    const e = describeError(new ApiError(409, undefined, msg))
    expect(e.title).toBe('No se puede borrar una orden que tiene líneas')
    expect(e.original).toBe(msg)
  })
})

describe('sesión (cuentas de BD)', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('respuesta 401 -> lanza SesionExpirada', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify({ message: 'x' }), { status: 401 }))
    )
    await expect(api.list()).rejects.toBeInstanceOf(SesionExpirada)
    await expect(auth.yo()).rejects.toBeInstanceOf(SesionExpirada)
  })

  it('envía la cookie (credentials: include)', async () => {
    const f = vi.fn(
      async (_url: string, _init?: RequestInit) =>
        new Response('[]', { status: 200 })
    )
    vi.stubGlobal('fetch', f)
    await api.list()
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
