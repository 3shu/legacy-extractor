import { Injectable } from '@nestjs/common';
import { randomBytes } from 'node:crypto';

/** Sesión de una persona: sus credenciales de BD viven solo en la memoria del servidor. */
export type Sesion = { usuario: string; contrasena: string; roles: string[]; ultimoUso: number };

const minutos = () => Number(process.env.LX_REACT_SESION_MINUTOS ?? 30);

/**
 * Sesiones en memoria, caducan por inactividad (LX_REACT_SESION_MINUTOS, 30 por defecto).
 * ponytail: un solo proceso; si la API se reinicia, todos vuelven a /login. Varias instancias
 * necesitarían un almacén compartido (y cifrar las credenciales en él).
 */
@Injectable()
export class SesionesService {
  private readonly sesiones = new Map<string, Sesion>();

  crear(usuario: string, contrasena: string, roles: string[]): string {
    for (const [id, s] of this.sesiones) if (this.caducada(s)) this.sesiones.delete(id);
    const id = randomBytes(32).toString('base64url');
    this.sesiones.set(id, { usuario, contrasena, roles, ultimoUso: Date.now() });
    return id;
  }

  /** La sesión vigente (renueva el último uso) o undefined si no existe o caducó. */
  obtener(id: string): Sesion | undefined {
    const s = this.sesiones.get(id);
    if (!s) return undefined;
    if (this.caducada(s)) {
      this.sesiones.delete(id);
      return undefined;
    }
    s.ultimoUso = Date.now();
    return s;
  }

  cerrar(id: string): void {
    this.sesiones.delete(id);
  }

  private caducada(s: Sesion): boolean {
    return Date.now() - s.ultimoUso > minutos() * 60_000;
  }
}
