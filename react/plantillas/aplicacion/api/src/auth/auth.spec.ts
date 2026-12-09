import { Controller, Get, INestApplication, ValidationPipe } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import { OracleService } from '../oracle.service';
import { AuthModule } from './auth.controller';
import { Roles } from './roles.decorator';

// Rutas de prueba: una que solo exige sesión y otra que exige el rol LX_VENTAS.
@Controller('prueba')
class PruebaController {
  @Get('libre') libre() { return { ok: true }; }
  @Roles('LX_VENTAS') @Get('ventas') ventas() { return { ok: true }; }
}

const oraErr = (n: number) => Object.assign(new Error(`ORA-${String(n).padStart(5, '0')}: x`), { errorNum: n });

// Oracle falso: 'mala' -> ORA-01017, 'bloqueada' -> ORA-28000; LX_CONSULTA no tiene roles.
const oracleFalso = {
  conectar: jest.fn(async (usuario: string, contrasena: string) => {
    if (contrasena === 'mala') throw oraErr(1017);
    if (contrasena === 'bloqueada') throw oraErr(28000);
    return {
      execute: async (sql: string) => ({
        rows: /session_roles/i.test(sql)
          ? usuario === 'LX_CONSULTA' ? [] : [{ ROLE: 'LX_VENTAS' }]
          : [{ USUARIO: usuario.toUpperCase() }],
      }),
      close: async () => undefined,
    };
  }),
};

let app: INestApplication;
let base: string;

beforeAll(async () => {
  const mod = await Test.createTestingModule({ imports: [AuthModule], controllers: [PruebaController] })
    .overrideProvider(OracleService).useValue(oracleFalso)
    .compile();
  app = mod.createNestApplication({ logger: false });
  app.useGlobalPipes(new ValidationPipe({ transform: true, whitelist: true }));
  await app.listen(0);
  base = await app.getUrl();
});

afterAll(() => app.close());
afterEach(() => { delete process.env.LX_REACT_SESION_MINUTOS; jest.restoreAllMocks(); });

const login = (usuario: string, contrasena: string) =>
  fetch(`${base}/api/auth/login`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ usuario, contrasena }),
  });

const cookieDe = (r: Response) => r.headers.get('set-cookie')!.split(';')[0];
const get = (ruta: string, cookie?: string) => fetch(`${base}${ruta}`, { headers: cookie ? { cookie } : {} });

describe('autenticación con cuentas de BD', () => {
  it('login correcto crea sesión y cookie HttpOnly SameSite=Strict', async () => {
    const r = await login('lx_vendedor', 'buena');
    expect(r.status).toBe(200);
    expect(await r.json()).toEqual({ usuario: 'LX_VENDEDOR', roles: ['LX_VENTAS'] });
    const cookie = r.headers.get('set-cookie')!;
    expect(cookie).toMatch(/^lx_sesion=[\w-]{20,};/);
    expect(cookie).toMatch(/HttpOnly/);
    expect(cookie).toMatch(/SameSite=Strict/);
    expect(cookie).toMatch(/Path=\//);
    expect(cookie).not.toMatch(/buena/);
    const yo = await get('/api/auth/yo', cookieDe(r));
    expect(yo.status).toBe(200);
    expect(await yo.json()).toEqual({ usuario: 'LX_VENDEDOR', roles: ['LX_VENTAS'] });
  });

  it('ORA-01017 -> 401 "Usuario o contraseña incorrectos"', async () => {
    const r = await login('LX_VENDEDOR', 'mala');
    expect(r.status).toBe(401);
    expect((await r.json()).message).toBe('Usuario o contraseña incorrectos');
    expect(r.headers.get('set-cookie')).toBeNull();
  });

  it('ORA-28000 -> 401 "Cuenta bloqueada"', async () => {
    const r = await login('LX_VENDEDOR', 'bloqueada');
    expect(r.status).toBe(401);
    expect((await r.json()).message).toBe('Cuenta bloqueada');
  });

  it('login sin contraseña -> 400', async () => {
    const r = await fetch(`${base}/api/auth/login`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ usuario: 'X' }),
    });
    expect(r.status).toBe(400);
  });

  it('sin cookie o cookie desconocida -> 401', async () => {
    expect((await get('/prueba/libre')).status).toBe(401);
    expect((await get('/prueba/libre', 'lx_sesion=no-existe')).status).toBe(401);
    expect((await get('/api/auth/yo', 'otra=1; lx_sesion=tampoco')).status).toBe(401);
  });

  it('sesión inactiva más de LX_REACT_SESION_MINUTOS -> 401', async () => {
    process.env.LX_REACT_SESION_MINUTOS = '5';
    const cookie = cookieDe(await login('LX_VENDEDOR', 'buena'));
    const ahora = Date.now();
    jest.spyOn(Date, 'now').mockReturnValue(ahora + 4 * 60_000);
    expect((await get('/prueba/libre', cookie)).status).toBe(200); // renueva el último uso
    jest.spyOn(Date, 'now').mockReturnValue(ahora + 8 * 60_000);
    expect((await get('/prueba/libre', cookie)).status).toBe(200); // 4 min desde el último uso
    jest.spyOn(Date, 'now').mockReturnValue(ahora + 14 * 60_000);
    expect((await get('/prueba/libre', cookie)).status).toBe(401);
  });

  it('ruta con @Roles(LX_VENTAS) y usuario sin el rol -> 403; con el rol -> 200', async () => {
    const consulta = cookieDe(await login('LX_CONSULTA', 'buena'));
    expect((await get('/prueba/libre', consulta)).status).toBe(200);
    expect((await get('/prueba/ventas', consulta)).status).toBe(403);
    const vendedor = cookieDe(await login('LX_VENDEDOR', 'buena'));
    expect((await get('/prueba/ventas', vendedor)).status).toBe(200);
  });

  it('logout -> 204 y la cookie deja de valer', async () => {
    const cookie = cookieDe(await login('LX_VENDEDOR', 'buena'));
    const r = await fetch(`${base}/api/auth/logout`, { method: 'POST', headers: { cookie } });
    expect(r.status).toBe(204);
    expect(r.headers.get('set-cookie')).toMatch(/lx_sesion=;.*Max-Age=0/);
    expect((await get('/api/auth/yo', cookie)).status).toBe(401);
  });
});
