import { BadRequestException, NotFoundException } from '@nestjs/common';
import { businessMessage, toHttp } from './oracle-error.filter';

const oraErr = (n: number, msg: string) => Object.assign(new Error(msg), { errorNum: n });

describe('errores de Oracle a HTTP', () => {
  it.each([20000, 20001, 20500, 20999])('ORA-%d (RAISE_APPLICATION_ERROR) -> 409 { code, message }', (n) => {
    const err = oraErr(n, `ORA-${n}: Mensaje de negocio\nORA-06512: at "ESQ.PKG", line 30`);
    expect(toHttp(err)).toEqual([409, { code: n, message: 'Mensaje de negocio' }]);
  });

  // Restricciones de la BD: Forms las muestra (FRM-40508/40509/40510 + ORA-); el usuario debe verlas, no un 500.
  it.each([1, 1400, 1407, 2290, 2291, 2292, 12899])('ORA-%d (restricción) -> 409 { code, message }', (n) => {
    const err = oraErr(n, `ORA-${String(n).padStart(5, '0')}: restricción (ESQ.SYS_C1) violada\nHelp: https://docs.oracle.com/`);
    expect(toHttp(err)).toEqual([409, { code: n, message: 'restricción (ESQ.SYS_C1) violada' }]);
  });

  it.each([19999, 21000, 942, 6502])('ORA-%d fuera de rango -> 500 sin detalles', (n) => {
    expect(toHttp(oraErr(n, `ORA-${n}: secreto`))).toEqual([500, { code: 0, message: 'Error interno del servidor' }]);
  });

  it('error genérico -> 500', () => expect(toHttp(new Error('boom'))[0]).toBe(500));

  it('HttpException de Nest se respeta', () => {
    expect(toHttp(new BadRequestException({ code: 0, message: 'x' }))).toEqual([400, { code: 0, message: 'x' }]);
    expect(toHttp(new NotFoundException())[0]).toBe(404);
  });

  it('businessMessage solo quita el prefijo ORA-', () => {
    expect(businessMessage('ORA-20003: Falta el motivo')).toBe('Falta el motivo');
    expect(businessMessage('otra cosa: x')).toBe('otra cosa: x');
  });
});
