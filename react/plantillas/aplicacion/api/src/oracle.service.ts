import { Inject, Injectable, Scope, UnauthorizedException } from '@nestjs/common';
import { REQUEST } from '@nestjs/core';
import oracledb from 'oracledb';
import type { Sesion } from './auth/sesiones.service';

// Columnas como objetos { alias: valor } en lugar de arreglos.
oracledb.outFormat = oracledb.OUT_FORMAT_OBJECT;

/**
 * Acceso a Oracle como el usuario de BD de la sesión (como Forms: USER, roles y sinónimos funcionan igual).
 * node-oracledb thin no admite pool heterogéneo (NJS-089, verificado con node-oracledb 26): se abre una
 * conexión por llamada con las credenciales de la sesión. ponytail: ~20-60 ms por llamada en local; si pesa,
 * un pool homogéneo por usuario (Map usuario -> pool) con cierre por inactividad.
 * Ámbito REQUEST: cada petición ve su propia sesión (la deja SesionGuard en req.sesion).
 */
@Injectable({ scope: Scope.REQUEST })
export class OracleService {
  constructor(@Inject(REQUEST) private readonly req: { sesion?: Sesion }) {}

  /** Conexión con credenciales explícitas (login). Lanza el error de Oracle tal cual (ORA-01017, ORA-28000...). */
  conectar(usuario: string, contrasena: string): Promise<oracledb.Connection> {
    return oracledb.getConnection({
      user: usuario,
      password: contrasena,
      connectString: process.env.LX_REACT_DB_DSN ?? 'localhost:1522/FREEPDB1',
    });
  }

  /** Ejecuta fn como el usuario de la sesión, en una transacción: COMMIT si termina bien, ROLLBACK si lanza. */
  async run<T>(fn: (c: oracledb.Connection) => Promise<T>): Promise<T> {
    const s = this.req.sesion;
    if (!s) throw new UnauthorizedException({ message: 'Sesión no válida o caducada' });
    const c = await this.conectar(s.usuario, s.contrasena);
    try {
      const r = await fn(c);
      await c.commit();
      return r;
    } catch (e) {
      await c.rollback().catch(() => undefined);
      throw e;
    } finally {
      await c.close();
    }
  }
}
