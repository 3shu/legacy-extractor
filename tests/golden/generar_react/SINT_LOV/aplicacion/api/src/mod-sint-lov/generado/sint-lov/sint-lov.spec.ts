// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.
// Comprueba el SQL generado con una conexión falsa (sin BD).
import { NotFoundException } from '@nestjs/common';
import { SintLovService } from './sint-lov.service';

function fakeDb(rowsAffected = 1) {
  const llamadas: { sql: string; binds: Record<string, unknown> }[] = [];
  const conn = {
    execute: jest.fn(async (sql: string, binds?: Record<string, unknown>) => {
      llamadas.push({ sql, binds: binds ?? {} });
      return { rows: [], rowsAffected, outBinds: {} };
    }),
  };
  const db = { run: (fn: (c: unknown) => Promise<unknown>) => fn(conn) };
  const svc = new SintLovService(db as never);
  svc.reglas = {}; // solo el SQL generado; manual/ tiene sus propias pruebas
  return { svc, llamadas };
}

describe('SINT_LOV (generado)', () => {
  it('acción que manual/ no define: 404', () => {
    expect(() => fakeDb().svc.accion('no-existe', {})).toThrow(NotFoundException);
  });
  it('B02: consulta POLIZA sin calificar el esquema, con ROWID y sus filtros', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.listB02({});
    expect(llamadas[0].sql).toContain('FROM POLIZA');
    expect(llamadas[0].sql).not.toMatch(/\w\.POLIZA\b/);
    expect(llamadas[0].sql).toContain('ROWIDTOCHAR(ROWID)');
    expect(Object.keys(llamadas[0].binds).sort()).toEqual(["b01_codpol", "b01_numpol"]);
  });
  it('B02: alta con las columnas del bloque', async () => {
    const { svc, llamadas } = fakeDb();
    await svc.createB02({} as never);
    expect(llamadas[0].sql).toBe("INSERT INTO POLIZA (CODPOL, NUMPOL, CODPLAN) VALUES (:v_codpol, :v_numpol, :v_codplan)");
    expect(Object.keys(llamadas[0].binds).sort()).toEqual(["v_codplan", "v_codpol", "v_numpol"]);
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
    expect(llamadas[0].sql).toBe("DELETE FROM POLIZA WHERE ROWID = CHARTOROWID(:rowid_)");
    await expect(fakeDb(0).svc.deleteB02('AAA')).rejects.toBeInstanceOf(NotFoundException);
  });
});
