import { ArgumentsHost, Catch, ExceptionFilter, HttpException, Logger } from '@nestjs/common';

/**
 * Traduce errores a HTTP:
 *   - ORA-20000..20999 (RAISE_APPLICATION_ERROR de los paquetes y triggers del cliente) -> 409 { code, message };
 *     message es la primera línea sin el prefijo "ORA-20xxx: " (la web localiza por code).
 *   - Restricciones de la BD (ORA-00001 única, 01400/01407 NOT NULL, 02290 check, 02291/02292 FK, 12899 longitud)
 *     -> 409 { code, message }: Forms las muestra al usuario (FRM-40508/40509/40510 con el ORA- debajo).
 *   - HttpException de Nest -> se respeta tal cual.
 *   - Cualquier otro error -> 500 sin detalles internos (se registra en el log del servidor).
 */
const RESTRICCIONES = new Set([1, 1400, 1407, 2290, 2291, 2292, 12899]);

export function toHttp(err: unknown): [number, object] {
  if (err instanceof HttpException) {
    const r = err.getResponse();
    return [err.getStatus(), typeof r === 'string' ? { statusCode: err.getStatus(), message: r } : r];
  }
  const num = (err as { errorNum?: number })?.errorNum;
  if (typeof num === 'number' && ((num >= 20000 && num <= 20999) || RESTRICCIONES.has(num))) {
    return [409, { code: num, message: businessMessage((err as Error).message) }];
  }
  return [500, { code: 0, message: 'Error interno del servidor' }];
}

export function businessMessage(oraMessage: string): string {
  let line = oraMessage.split('\n')[0].trim();
  const colon = line.indexOf(':');
  if (line.startsWith('ORA-') && colon > 0) line = line.slice(colon + 1).trim();
  return line;
}

@Catch()
export class OracleErrorFilter implements ExceptionFilter {
  private readonly log = new Logger('OracleErrorFilter');

  catch(err: unknown, host: ArgumentsHost) {
    const [status, body] = toHttp(err);
    if (status >= 500) this.log.error(err);
    host.switchToHttp().getResponse<{ status(s: number): { json(b: object): void } }>().status(status).json(body);
  }
}
