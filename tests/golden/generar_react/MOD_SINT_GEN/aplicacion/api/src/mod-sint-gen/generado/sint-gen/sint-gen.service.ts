// Generado por legacy-extractor (generar --destino react) desde plan/SINT_GEN.json. NO EDITAR: se reescribe en
// cada ejecución. La lógica de la IA o de una persona va en ../../manual/sint-gen/reglas.ts (TAREAS_IA.json).
import { Injectable, NotFoundException } from '@nestjs/common';
import oracledb from 'oracledb';
import { OracleService } from '../../../oracle.service';
import { reglas as reglasManual } from '../../manual/sint-gen/reglas';
import type * as dto from './dto';

type Fila = Record<string, unknown>;
type Filtros = Record<string, string | undefined>;

/** Ganchos por bloque (manual/sint-gen/reglas.ts). Corren en la misma transacción que la operación generada. */
export type Ganchos = {
  despuesDeConsultar?: (c: oracledb.Connection, filas: Fila[], filtros: Filtros) => Promise<void>;
  antesDeGuardar?: (
    c: oracledb.Connection,
    op: 'insertar' | 'actualizar' | 'borrar',
    registro: Fila | null,
    rowid: string | null,
  ) => Promise<void>;
};
/** Acción con nombre (botones, validaciones al salir de un campo): POST accion/<nombre>; devuelve lo que la web necesite. */
export type Accion = (c: oracledb.Connection, cuerpo: Fila) => Promise<unknown>;
export type Reglas = Partial<Record<'B01' | 'B02', Ganchos>> & {
  acciones?: Record<string, Accion>;
};

const valor = (v: string | undefined) => (v === undefined || v === '' ? null : v);
/** 'aaaa-mm-dd' (o ISO) → Date local, como el DATE de Forms sin hora. */
const fecha = (v: unknown): Date | null => {
  if (v == null || v === '') return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(v));
  return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : new Date(String(v));
};

/** SINT_GEN — Clientes y pólizas (módulo MOD_SINT_GEN). Acceso como el usuario de la sesión; SQL sin calificar. */
@Injectable()
export class SintGenService {
  constructor(private readonly db: OracleService) {}

  /** manual/sint-gen/reglas.ts; las pruebas del SQL generado lo dejan vacío. */
  reglas: Reglas = reglasManual;

  /** Acción de manual/sint-gen/reglas.ts, en una transacción (COMMIT si termina bien). 404 si no existe. */
  accion(nombre: string, cuerpo: Fila): Promise<unknown> {
    const fn = Object.hasOwn(this.reglas.acciones ?? {}, nombre) ? this.reglas.acciones![nombre] : undefined;
    if (!fn) throw new NotFoundException(`Acción ${nombre} no definida en manual/sint-gen/reglas.ts`);
    return this.db.run((c) => fn(c, cuerpo));
  }


  // Generado: listado (maestro_detalle) · Origen: BLOQUE:B01
  listB01(q: Filtros): Promise<Fila[]> {
    const sql = "SELECT ROWIDTOCHAR(ROWID) AS \"rowid_\", CODCLI AS \"codcli\", NOMBRE AS \"nombre\" FROM CLIENTES ORDER BY CODCLI";
    const binds = {  };
    return this.db.run(async (c) => {
      const filas = (await c.execute<Fila>(sql, binds)).rows ?? [];
      await this.reglas['B01']?.despuesDeConsultar?.(c, filas, q);
      return filas;
    });
  }

  // Generado: alta · Origen: BLOQUE:B01 (COMMIT_FORM de un registro nuevo)
  createB01(d: dto.RegB01): Promise<void> {
    return this.db.run(async (c) => {
      await this.reglas['B01']?.antesDeGuardar?.(c, 'insertar', d as unknown as Fila, null);
      await c.execute("INSERT INTO CLIENTES (CODCLI, NOMBRE) VALUES (:v_codcli, :v_nombre)", { v_codcli: d.codcli ?? null, v_nombre: d.nombre ?? null });
    });
  }

  // Generado: cambio por ROWID (como Forms) · Origen: BLOQUE:B01
  updateB01(rowid: string, d: dto.RegB01): Promise<void> {
    return this.db.run(async (c) => {
      await this.reglas['B01']?.antesDeGuardar?.(c, 'actualizar', d as unknown as Fila, rowid);
      const r = await c.execute("UPDATE CLIENTES SET CODCLI = :v_codcli, NOMBRE = :v_nombre WHERE ROWID = CHARTOROWID(:rowid_)", { ...{ v_codcli: d.codcli ?? null, v_nombre: d.nombre ?? null }, rowid_: rowid });
      if (!r.rowsAffected) throw new NotFoundException();
    });
  }

  // Generado: borrado por ROWID · Origen: BLOQUE:B01
  deleteB01(rowid: string): Promise<void> {
    return this.db.run(async (c) => {
      await this.reglas['B01']?.antesDeGuardar?.(c, 'borrar', null, rowid);
      const r = await c.execute("DELETE FROM CLIENTES WHERE ROWID = CHARTOROWID(:rowid_)", { rowid_: rowid });
      if (!r.rowsAffected) throw new NotFoundException();
    });
  }

  // Generado: listado (maestro_detalle) · Origen: BLOQUE:B02
  listB02(q: Filtros): Promise<Fila[]> {
    const sql = "SELECT ROWIDTOCHAR(ROWID) AS \"rowid_\", CODCLI AS \"codcli\", NUMPOL AS \"numpol\", ESTADO AS \"estado\" FROM POLIZAS WHERE (CODCLI = :b01_codcli)";
    const binds = { b01_codcli: valor(q.b01_codcli) };
    return this.db.run(async (c) => {
      const filas = (await c.execute<Fila>(sql, binds)).rows ?? [];
      // Generado: lookup_descripcion@1 · Origen: TRIGGER:B02.POST-QUERY (POST-QUERY por fila, como Forms)
      // ponytail: una llamada por fila (N+1, igual que Forms); si pesa, pasarlo a JOIN en la consulta.
      for (const fila of filas) {
        const r = await c.execute<Fila>("BEGIN\nBEGIN\n  SELECT descrip INTO :b02_descramo FROM ramos WHERE codramo = :b02_numpol;\nEXCEPTION\n  WHEN NO_DATA_FOUND THEN\n    :b02_descramo := NULL;\nEND;\nEND;", {
          b02_numpol: (fila.numpol ?? null) as never,
          b02_descramo: { dir: oracledb.BIND_OUT, type: oracledb.STRING, maxSize: 4000 },
        });
        const out = (r.outBinds ?? {}) as Fila;
        fila.descramo = out.b02_descramo ?? null;
      }
      await this.reglas['B02']?.despuesDeConsultar?.(c, filas, q);
      return filas;
    });
  }

  // Generado: alta · Origen: BLOQUE:B02 (COMMIT_FORM de un registro nuevo)
  createB02(d: dto.RegB02): Promise<void> {
    return this.db.run(async (c) => {
      await this.reglas['B02']?.antesDeGuardar?.(c, 'insertar', d as unknown as Fila, null);
      await c.execute("INSERT INTO POLIZAS (CODCLI, NUMPOL, ESTADO) VALUES (:v_codcli, :v_numpol, :v_estado)", { v_codcli: d.codcli ?? null, v_numpol: d.numpol ?? null, v_estado: d.estado ?? null });
    });
  }

  // Generado: cambio por ROWID (como Forms) · Origen: BLOQUE:B02
  updateB02(rowid: string, d: dto.RegB02): Promise<void> {
    return this.db.run(async (c) => {
      await this.reglas['B02']?.antesDeGuardar?.(c, 'actualizar', d as unknown as Fila, rowid);
      const r = await c.execute("UPDATE POLIZAS SET CODCLI = :v_codcli, NUMPOL = :v_numpol, ESTADO = :v_estado WHERE ROWID = CHARTOROWID(:rowid_)", { ...{ v_codcli: d.codcli ?? null, v_numpol: d.numpol ?? null, v_estado: d.estado ?? null }, rowid_: rowid });
      if (!r.rowsAffected) throw new NotFoundException();
    });
  }

  // Generado: borrado por ROWID · Origen: BLOQUE:B02 (FK de la BD: ORA-02292 → 409)
  deleteB02(rowid: string): Promise<void> {
    return this.db.run(async (c) => {
      await this.reglas['B02']?.antesDeGuardar?.(c, 'borrar', null, rowid);
      const r = await c.execute("DELETE FROM POLIZAS WHERE ROWID = CHARTOROWID(:rowid_)", { rowid_: rowid });
      if (!r.rowsAffected) throw new NotFoundException();
    });
  }

  // Generado: lista de valores · Origen: LOV:LV_RAMOS, GRUPO_REGISTROS:RG_RAMOS
  lovLV_RAMOS(q: Filtros): Promise<Fila[]> {
    return this.db.run(async (c) => {
      const r = await c.execute<unknown[]>("SELECT codramo, descrip FROM ramos ORDER BY 1", {}, { outFormat: oracledb.OUT_FORMAT_ARRAY });
      return (r.rows ?? []).map((x) => ({ "CODRAMO": x[0], "DESCRIP": x[1] }));
    });
  }
}
