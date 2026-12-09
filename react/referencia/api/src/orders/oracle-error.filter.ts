import { ArgumentsHost, Catch, ExceptionFilter, HttpException, Logger } from '@nestjs/common';
import { CannotDeleteMasterError } from './rules';

/**
 * Traduce errores a HTTP con los mismos códigos y cuerpos que OrdersController.cs:
 *   - ORA-20001..20006 (RAISE_APPLICATION_ERROR de pkg_orders, pkg_pricing y los
 *     triggers de Order_Items) -> 409 { code, message }; message es la primera línea
 *     sin el prefijo "ORA-2000x: " (el frontend localiza por code).
 *   - Bloqueo de borrado del maestro (ON-CHECK-DELETE-MASTER) -> 409 { success: false, message }.
 *   - HttpException de Nest -> se respeta tal cual.
 *   - Cualquier otro error -> 500 sin detalles internos.
 */
export function toHttp(err: unknown): [number, object] {
  if (err instanceof HttpException) {
    const r = err.getResponse();
    return [err.getStatus(), typeof r === 'string' ? { statusCode: err.getStatus(), message: r } : r];
  }
  if (err instanceof CannotDeleteMasterError) {
    return [409, { success: false, message: err.message }];
  }
  const num = (err as { errorNum?: number })?.errorNum;
  if (typeof num === 'number' && num >= 20001 && num <= 20006) {
    return [409, { code: num, message: businessMessage((err as Error).message) }];
  }
  return [500, { code: 0, message: 'Error interno del servidor' }];
}

/** Igual que BusinessError() de OrdersController.cs. */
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
