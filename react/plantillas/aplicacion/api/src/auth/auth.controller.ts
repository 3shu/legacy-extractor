import { Body, Controller, Get, Global, HttpCode, Module, Post, Req, Res, UnauthorizedException } from '@nestjs/common';
import { APP_GUARD } from '@nestjs/core';
import { ApiTags } from '@nestjs/swagger';
import { IsNotEmpty, IsString } from 'class-validator';
import { OracleService } from '../oracle.service';
import { Publica } from './roles.decorator';
import { COOKIE, SesionGuard, leerCookie } from './sesion.guard';
import { Sesion, SesionesService } from './sesiones.service';

export class LoginDto {
  @IsString() @IsNotEmpty() usuario!: string;
  @IsString() @IsNotEmpty() contrasena!: string;
}

// Errores de Oracle al conectar que son culpa de las credenciales: 401 con mensaje claro, no 500.
const ERRORES_LOGIN: Record<number, string> = {
  1017: 'Usuario o contraseña incorrectos',
  28000: 'Cuenta bloqueada',
  28001: 'Contraseña caducada',
};

type Respuesta = { setHeader(nombre: string, valor: string): void };
const cookie = (valor: string, extra = '') => `${COOKIE}=${valor}; HttpOnly; SameSite=Strict; Path=/${extra}`;

/** Fase 1 replica Forms: cada persona entra con su usuario de BD (recomendación de mejora en MEJORAS_SEGURIDAD.md). */
@ApiTags('auth')
@Controller('api/auth')
export class AuthController {
  constructor(private readonly db: OracleService, private readonly sesiones: SesionesService) {}

  @Publica()
  @Post('login')
  @HttpCode(200)
  async login(@Body() dto: LoginDto, @Res({ passthrough: true }) res: Respuesta) {
    let c;
    try {
      c = await this.db.conectar(dto.usuario, dto.contrasena);
    } catch (e) {
      const mensaje = ERRORES_LOGIN[(e as { errorNum?: number }).errorNum ?? -1];
      if (mensaje) throw new UnauthorizedException({ message: mensaje });
      throw e;
    }
    try {
      const usuario = (await c.execute<{ USUARIO: string }>('SELECT USER AS usuario FROM dual')).rows![0].USUARIO;
      const roles = ((await c.execute<{ ROLE: string }>('SELECT role FROM session_roles ORDER BY role')).rows ?? []).map((r) => r.ROLE);
      res.setHeader('Set-Cookie', cookie(this.sesiones.crear(usuario, dto.contrasena, roles)));
      return { usuario, roles };
    } finally {
      await c.close();
    }
  }

  @Publica()
  @Post('logout')
  @HttpCode(204)
  logout(@Req() req: { headers: { cookie?: string } }, @Res({ passthrough: true }) res: Respuesta) {
    const id = leerCookie(req.headers.cookie, COOKIE);
    if (id) this.sesiones.cerrar(id);
    res.setHeader('Set-Cookie', cookie('', '; Max-Age=0'));
  }

  @Get('yo')
  yo(@Req() req: { sesion: Sesion }) {
    return { usuario: req.sesion.usuario, roles: req.sesion.roles };
  }
}

/** Autenticación + acceso a Oracle como el usuario de la sesión. Importarlo en el módulo raíz. */
@Global()
@Module({
  controllers: [AuthController],
  providers: [OracleService, SesionesService, { provide: APP_GUARD, useClass: SesionGuard }],
  exports: [OracleService, SesionesService],
})
export class AuthModule {}
