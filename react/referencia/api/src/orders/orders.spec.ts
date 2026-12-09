import { BadRequestException, NotFoundException } from '@nestjs/common';
import { businessMessage, toHttp } from './oracle-error.filter';
import { OrdersService } from './orders.service';
import { CANNOT_DELETE_MASTER_MESSAGE, CannotDeleteMasterError, lineTotal, payMethodOrDefault } from './rules';

describe('total de línea: NVL(QUANTITY,0) * NVL(UNIT_PRICE,0)', () => {
  it.each([
    [2, 10, 20], [1, 99.99, 99.99], [0, 50, 0], [5, 0, 0], [10, 2.5, 25],
    [null, 10, 0], [3, null, 0], [null, null, 0], [undefined, 4, 0],
  ])('%p x %p = %p', (q, p, esperado) => {
    expect(lineTotal(q, p)).toBe(esperado);
  });
});

describe('método de pago por defecto: NVL(:CTRL.PAY_METHOD, \'Cash\')', () => {
  it.each([[undefined, 'Cash'], [null, 'Cash'], ['', 'Cash'], ['  ', 'Cash'], ['Card', 'Card']])(
    '%p -> %p', (entrada, esperado) => expect(payMethodOrDefault(entrada)).toBe(esperado));
});

describe('mapeo de errores a HTTP (igual que OrdersController.cs)', () => {
  const oraErr = (n: number, msg: string) => Object.assign(new Error(msg), { errorNum: n });

  it.each([20001, 20002, 20003, 20004, 20005, 20006])('ORA-%d -> 409 { code, message }', (n) => {
    const err = oraErr(n, `ORA-${n}: Mensaje de negocio\nORA-06512: at "APP_DATA.PKG_ORDERS", line 30\nHelp: https://docs.oracle.com/error-help/db/ora-${n}/`);
    expect(toHttp(err)).toEqual([409, { code: n, message: 'Mensaje de negocio' }]);
  });

  it.each([20000, 20007, 1400])('ORA-%d fuera de rango -> 500 sin detalles', (n) => {
    expect(toHttp(oraErr(n, `ORA-${n}: secreto`))).toEqual([500, { code: 0, message: 'Error interno del servidor' }]);
  });

  it('error genérico -> 500', () => {
    expect(toHttp(new Error('boom'))[0]).toBe(500);
  });

  it('bloqueo de borrado -> 409 { success: false, message exacto }', () => {
    expect(toHttp(new CannotDeleteMasterError())).toEqual(
      [409, { success: false, message: 'Cannot delete master record when matching detail records exist.' }]);
  });

  it('HttpException de Nest se respeta', () => {
    expect(toHttp(new BadRequestException({ code: 0, message: 'status is required' })))
      .toEqual([400, { code: 0, message: 'status is required' }]);
    expect(toHttp(new NotFoundException())[0]).toBe(404);
  });

  it('businessMessage solo quita el prefijo ORA-', () => {
    expect(businessMessage('ORA-20003: Cancel reason required')).toBe('Cancel reason required');
    expect(businessMessage('otra cosa: x')).toBe('otra cosa: x');
  });
});

// Conexión falsa: registra el SQL y responde según el texto de la consulta.
function fakeDb(detailCount: number) {
  const sql: string[] = [];
  const binds: unknown[] = [];
  let seq = 100;
  const conn = {
    execute: jest.fn(async (s: string, b?: unknown) => {
      sql.push(s); binds.push(b);
      if (s.includes('COUNT(*)')) return { rows: [{ N: detailCount }] };
      if (s.includes('NEXTVAL')) return { rows: [{ ID: ++seq }] };
      return { rows: [] };
    }),
  };
  const db = { run: (fn: (c: unknown) => Promise<unknown>) => fn(conn) };
  return { svc: new OrdersService(db as never), sql, binds };
}

describe('ON-CHECK-DELETE-MASTER: borrado del maestro', () => {
  it('con líneas: lanza el mensaje exacto y no ejecuta DELETE', async () => {
    const { svc, sql } = fakeDb(2);
    await expect(svc.delete(42)).rejects.toThrow(CANNOT_DELETE_MASTER_MESSAGE);
    expect(sql.some((s) => s.startsWith('DELETE'))).toBe(false);
  });

  it('sin líneas: borra la orden', async () => {
    const { svc, sql } = fakeDb(0);
    await svc.delete(42);
    expect(sql).toContain('DELETE FROM ORDERS WHERE ORDER_ID = :orderId');
  });
});

describe('PRE-INSERT: IDs desde secuencias', () => {
  it('ORDER_ID viene de ORDER_SEQ e ignora el del cliente; ITEM_ID de ITEM_SEQ; total recalculado', async () => {
    const { svc, sql, binds } = fakeDb(0);
    const id = await svc.create({ orderId: 999999, items: [{ itemId: 5, quantity: null, unitPrice: 4, totalPrice: 77 }] });
    expect(id).toBe(101);
    expect(sql.filter((s) => s.includes('NEXTVAL'))).toEqual([
      'SELECT ORDER_SEQ.NEXTVAL AS ID FROM DUAL', 'SELECT ITEM_SEQ.NEXTVAL AS ID FROM DUAL']);
    expect(binds.at(-1)).toMatchObject({ itemId: 102, orderIdFk: 101, totalPrice: 0 });
  });
});
