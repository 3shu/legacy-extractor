import { CanActivate, ExecutionContext, ForbiddenException, Injectable, UnauthorizedException } from '@nestjs/common';
import { Reflector } from '@nestjs/core';
import { PUBLICA, ROLES } from './roles.decorator';
import { Sesion, SesionesService } from './sesiones.service';

export const COOKIE = 'lx_sesion';

/** Valor de una cookie del encabezado Cookie (sin cookie-parser). */
export function leerCookie(cabecera: string | undefined, nombre: string): string | undefined {
  for (const parte of (cabecera ?? '').split(';')) {
    const [k, ...v] = parte.trim().split('=');
    if (k === nombre) return v.join('=');
  }
  return undefined;
}

/** Guard global: sin cookie de sesión válida -> 401; @Roles sin el rol -> 403. Deja la sesión en req.sesion. */
@Injectable()
export class SesionGuard implements CanActivate {
  constructor(private readonly reflector: Reflector, private readonly sesiones: SesionesService) {}

  canActivate(ctx: ExecutionContext): boolean {
    const destino = [ctx.getHandler(), ctx.getClass()];
    if (this.reflector.getAllAndOverride<boolean>(PUBLICA, destino)) return true;
    const req = ctx.switchToHttp().getRequest<{ headers: { cookie?: string }; sesion?: Sesion }>();
    const id = leerCookie(req.headers.cookie, COOKIE);
    const sesion = id ? this.sesiones.obtener(id) : undefined;
    if (!sesion) throw new UnauthorizedException({ message: 'Sesión no válida o caducada' });
    req.sesion = sesion;
    const roles = this.reflector.getAllAndOverride<string[] | undefined>(ROLES, destino);
    if (roles && !roles.some((r) => sesion.roles.includes(r))) {
      throw new ForbiddenException({ message: 'No tiene permiso para esta operación' });
    }
    return true;
  }
}
