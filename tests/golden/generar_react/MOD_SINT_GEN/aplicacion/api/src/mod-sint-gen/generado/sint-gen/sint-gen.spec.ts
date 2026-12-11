// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
// Comprueba el SQL generado con una conexión falsa (sin BD).
import { NotFoundException } from '@nestjs/common';
import { SintGenService } from './sint-gen.service';

function fakeDb(rowsAffected = 1) {
  const llamadas: { sql: string; binds: Record<string, unknown> }[] = [];
  const conn = {
    execute: jest.fn(async (sql: string, binds?: Record<string, unknown>) => {
      llamadas.push({ sql, binds: binds ?? {} });
      return { rows: [], rowsAffected, outBinds: {} };
    }),
  };
  const db = { run: (fn: (c: unknown) => Promise<unknown>) => fn(conn) };
  const svc = new SintGenService(db as never);
  svc.reglas = {}; // solo el SQL generado; manual/ tiene sus propias pruebas
  return { svc, llamadas };
}

describe('SINT_GEN (generado)', () => {
  it('acción que manual/ no define: 404', () => {
    expect(() => fakeDb().svc.accion('no-existe', {})).toThrow(NotFoundException);
  });
  it('B01: consulta CLIENTES sin calificar el esquema, con ROWID y sus filtros', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.listB01({});
    expect(llamadas[0].sql).toContain('FROM CLIENTES');
    expect(llamadas[0].sql).not.toMatch(/\w\.CLIENTES\b/);
    expect(llamadas[0].sql).toContain('ROWIDTOCHAR(ROWID)');
    expect(Object.keys(llamadas[0].binds).sort()).toEqual([]);
  });
  it('B01: alta con las columnas del bloque', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.createB01({} as never);
    expect(llamadas[0].sql).toBe("INSERT INTO CLIENTES (CODCLI, NOMBRE) VALUES (:v_codcli, :v_nombre)");
    expect(Object.keys(llamadas[0].binds).sort()).toEqual(["v_codcli", "v_nombre"]);
  });
  it('B01: cambio por ROWID; 404 si ya no existe', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.updateB01('AAA', {} as never);
    expect(llamadas[0].sql).toMatch(/WHERE ROWID = CHARTOROWID\(:rowid_\)$/);
    expect(llamadas[0].binds.rowid_).toBe('AAA');
    await expect(fakeDb(0).svc.updateB01('AAA', {} as never)).rejects.toBeInstanceOf(NotFoundException);
  });
  it('B01: borrado por ROWID; 404 si ya no existe', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.deleteB01('AAA');
    expect(llamadas[0].sql).toBe("DELETE FROM CLIENTES WHERE ROWID = CHARTOROWID(:rowid_)");
    await expect(fakeDb(0).svc.deleteB01('AAA')).rejects.toBeInstanceOf(NotFoundException);
  });
  it('B02: consulta POLIZAS sin calificar el esquema, con ROWID y sus filtros', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.listB02({});
    expect(llamadas[0].sql).toContain('FROM POLIZAS');
    expect(llamadas[0].sql).not.toMatch(/\w\.POLIZAS\b/);
    expect(llamadas[0].sql).toContain('ROWIDTOCHAR(ROWID)');
    expect(Object.keys(llamadas[0].binds).sort()).toEqual(["b01_codcli"]);
  });
  it('B02: alta con las columnas del bloque', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.createB02({} as never);
    expect(llamadas[0].sql).toBe("INSERT INTO POLIZAS (CODCLI, NUMPOL, ESTADO) VALUES (:v_codcli, :v_numpol, :v_estado)");
    expect(Object.keys(llamadas[0].binds).sort()).toEqual(["v_codcli", "v_estado", "v_numpol"]);
  });
  it('B02: cambio por ROWID; 404 si ya no existe', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.updateB02('AAA', {} as never);
    expect(llamadas[0].sql).toMatch(/WHERE ROWID = CHARTOROWID\(:rowid_\)$/);
    expect(llamadas[0].binds.rowid_).toBe('AAA');
    await expect(fakeDb(0).svc.updateB02('AAA', {} as never)).rejects.toBeInstanceOf(NotFoundException);
  });
  it('B02: borrado por ROWID; 404 si ya no existe', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.deleteB02('AAA');
    expect(llamadas[0].sql).toBe("DELETE FROM POLIZAS WHERE ROWID = CHARTOROWID(:rowid_)");
    await expect(fakeDb(0).svc.deleteB02('AAA')).rejects.toBeInstanceOf(NotFoundException);
  });
});
