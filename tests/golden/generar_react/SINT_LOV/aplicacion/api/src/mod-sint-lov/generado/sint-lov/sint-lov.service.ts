// Generado por legacy-extractor (generar --destino react) desde plan/SINT_LOV.json. NO EDITAR: se reescribe en
// cada ejecución. La lógica de la IA o de una persona va en ../../manual/sint-lov/reglas.ts (TAREAS_IA.json).
import { Injectable, NotFoundException } from '@nestjs/common';
import oracledb from 'oracledb';
import { OracleService } from '../../../oracle.service';
import { reglas as reglasManual } from '../../manual/sint-lov/reglas';
import type * as dto from './dto';

type Fila = Record<string, unknown>;
type Filtros = Record<string, string | undefined>;

/** Ganchos por bloque (manual/sint-lov/reglas.ts). Corren en la misma transacción que la operación generada. */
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
export type Reglas = Partial<Record<'B02', Ganchos>> & {
  acciones?: Record<string, Accion>;
};

const valor = (v: string | undefined) => (v === undefined || v === '' ? null : v);
/** 'aaaa-mm-dd' (o ISO) → Date local, como el DATE de Forms sin hora. */
const fecha = (v: unknown): Date | null => {
  if (v == null || v === '') return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(v));
  return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : new Date(String(v));
};

/** SINT_LOV — Pólizas por producto (módulo MOD_SINT_LOV). Acceso como el usuario de la sesión; SQL sin calificar. */
@Injectable()
export class SintLovService {
  constructor(private readonly db: OracleService) {}

  /** manual/sint-lov/reglas.ts; las pruebas del SQL generado lo dejan vacío. */
  reglas: Reglas = reglasManual;

  /** Acción de manual/sint-lov/reglas.ts, en una transacción (COMMIT si termina bien). 404 si no existe. */
  accion(nombre: string, cuerpo: Fila): Promise<unknown> {
    const fn = Object.hasOwn(this.reglas.acciones ?? {}, nombre) ? this.reglas.acciones![nombre] : undefined;
    if (!fn) throw new NotFoundException(`Acción ${nombre} no definida en manual/sint-lov/reglas.ts`);
    return this.db.run((c) => fn(c, cuerpo));
  }


  // Generado: listado (crud_tabla) · Origen: BLOQUE:B02
  listB02(q: Filtros): Promise<Fila[]> {
    const sql = "SELECT ROWIDTOCHAR(ROWID) AS \"rowid_\", CODPOL AS \"codpol\", NUMPOL AS \"numpol\", CODPLAN AS \"codplan\" FROM POLIZA WHERE (CODPOL = :b01_codpol AND NUMPOL = :b01_numpol)";
    const binds = { b01_codpol: valor(q.b01_codpol), b01_numpol: valor(q.b01_numpol) };
    return this.db.run(async (c) => {
      const filas = (await c.execute<Fila>(sql, binds)).rows ?? [];
      await this.reglas['B02']?.despuesDeConsultar?.(c, filas, q);
      return filas;
    });
  }

  // Generado: alta · Origen: BLOQUE:B02 (COMMIT_FORM de un registro nuevo)
  createB02(d: dto.RegB02): Promise<void> {
    return this.db.run(async (c) => {
      await this.reglas['B02']?.antesDeGuardar?.(c, 'insertar', d as unknown as Fila, null);
      await c.execute("INSERT INTO POLIZA (CODPOL, NUMPOL, CODPLAN) VALUES (:v_codpol, :v_numpol, :v_codplan)", { v_codpol: d.codpol ?? null, v_numpol: d.numpol ?? null, v_codplan: d.codplan ?? null });
    });
  }

  // Generado: cambio por ROWID (como Forms) · Origen: BLOQUE:B02
  updateB02(rowid: string, d: dto.RegB02): Promise<void> {
    return this.db.run(async (c) => {
      await this.reglas['B02']?.antesDeGuardar?.(c, 'actualizar', d as unknown as Fila, rowid);
      const r = await c.execute("UPDATE POLIZA SET CODPOL = :v_codpol, NUMPOL = :v_numpol, CODPLAN = :v_codplan WHERE ROWID = CHARTOROWID(:rowid_)", { ...{ v_codpol: d.codpol ?? null, v_numpol: d.numpol ?? null, v_codplan: d.codplan ?? null }, rowid_: rowid });
      if (!r.rowsAffected) throw new NotFoundException();
    });
  }

  // Generado: borrado por ROWID · Origen: BLOQUE:B02
  deleteB02(rowid: string): Promise<void> {
    return this.db.run(async (c) => {
      await this.reglas['B02']?.antesDeGuardar?.(c, 'borrar', null, rowid);
      const r = await c.execute("DELETE FROM POLIZA WHERE ROWID = CHARTOROWID(:rowid_)", { rowid_: rowid });
      if (!r.rowsAffected) throw new NotFoundException();
    });
  }

  // Generado: lista de valores · Origen: LOV:LV_PLAN, GRUPO_REGISTROS:RG_PLAN
  lovLV_PLAN(q: Filtros): Promise<Fila[]> {
    return this.db.run(async (c) => {
      const r = await c.execute<unknown[]>("SELECT codplan, descplan FROM plan_prod WHERE codprod = :b02_codpol", { b02_codpol: valor(q.b02_codpol) }, { outFormat: oracledb.OUT_FORMAT_ARRAY });
      return (r.rows ?? []).map((x) => ({ "CODPLAN": x[0], "DESCPLAN": x[1] }));
    });
  }

  // Generado: lista de valores · Origen: LOV:LV_POL, GRUPO_REGISTROS:RG_POL
  lovLV_POL(q: Filtros): Promise<Fila[]> {
    return this.db.run(async (c) => {
      const r = await c.execute<unknown[]>("SELECT numpol FROM poliza WHERE codprod = :b01_codpol ORDER BY 1 DESC", { b01_codpol: valor(q.b01_codpol) }, { outFormat: oracledb.OUT_FORMAT_ARRAY });
      return (r.rows ?? []).map((x) => ({ "NUMPOL": x[0] }));
    });
  }

  // Generado: lista de valores · Origen: LOV:LV_PROD, GRUPO_REGISTROS:RG_PROD
  lovLV_PROD(q: Filtros): Promise<Fila[]> {
    return this.db.run(async (c) => {
      const r = await c.execute<unknown[]>("SELECT descprod, codprod FROM producto", {}, { outFormat: oracledb.OUT_FORMAT_ARRAY });
      return (r.rows ?? []).map((x) => ({ "DESCPROD": x[0], "CODPROD": x[1] }));
    });
  }
}
