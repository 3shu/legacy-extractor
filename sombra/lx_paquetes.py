"""Compila el paquete LX_<FORM> extraído por `planificar` y prueba su equivalencia con el código original (paso 12e).

    .venv/bin/python sombra/lx_paquetes.py <salida> <FORM>

Solo contra `lx-oracle`. Conexión: LX_PAQUETES_USUARIO / LX_PAQUETES_CONTRASENA (por defecto LX_SOMBRA_USUARIO /
LX_SOMBRA_CONTRASENA), LX_SOMBRA_DSN y, opcional, LX_PAQUETES_ESQUEMA (CURRENT_SCHEMA donde están las tablas y se
crea el paquete). Necesita privilegios para crear el paquete en ese esquema.

1. CREATE OR REPLACE de .pks y .pkb; cada error de compilación (ALL_ERRORS) es una diferencia.
2. Por procedimiento (las unidades privadas no se llaman), casos deterministas: valores de la columna del ítem
   (3 primeros distintos) + NULL, o NULL/0/1, NULL/'A', NULL/fecha fija; producto cartesiano, 20 como máximo.
3. Camino legado: el código original con la misma traducción del error (traducir_errores) y `bind_items`; las
   unidades extraídas que llame van declaradas en el bloque. Camino paquete: la llamada al procedimiento.
   Cada caso entre SAVEPOINT y ROLLBACK TO.
4. Compara los OUT / IN OUT y el error (código y primera línea). Con secuencia, los OUT solo por nulidad.
5. Escribe <salida>/plan/paquetes/RESULTADOS_PAQUETE_<FORM>.md. Código de salida = número de diferencias.

No prueba la traducción del error (la comparten los dos caminos: tests/test_paquetes.py) ni los efectos de DML.
"""

from __future__ import annotations

import datetime
import json
import os
import sys
from itertools import islice, product
from pathlib import Path

import oracledb

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from legacy_extractor.generacion.comun import elemento_modelo  # noqa: E402
from legacy_extractor.generacion.paquetes import partir_declare, texto_unidad, traducir_errores  # noqa: E402
from legacy_extractor.model import ADAPTADOR_DOCUMENTO  # noqa: E402
from sombra.lx_sombra import bind_items, cargar_env  # noqa: E402

_POR_TIPO = {"NUMBER": [None, 0, 1], "VARCHAR2": [None, "A"], "DATE": [None, datetime.datetime(2020, 1, 1)]}
_TIPO_BD = {"NUMBER": oracledb.DB_TYPE_NUMBER, "DATE": oracledb.DB_TYPE_DATE}


def casos(parametros: list[dict], valores: dict[str, list], limite: int = 20) -> list[dict]:
    """Producto cartesiano de los valores de los parámetros IN / IN OUT, en orden, los primeros `limite`."""
    entrada = [p["nombre"] for p in parametros if p["modo"] != "OUT"]
    return [dict(zip(entrada, c)) for c in islice(product(*(valores.get(n, [None]) for n in entrada)), limite)]


def iguales(legado: dict, paquete: dict, secuencia: bool) -> bool:
    if not secuencia:
        return legado == paquete
    return legado.keys() == paquete.keys() and legado["error"] == paquete["error"] and all(
        (legado[k] is None) == (paquete[k] is None) for k in legado if k != "error")


def _valores(cur, p: dict) -> list:
    if p.get("tabla") and p.get("columna"):
        cur.execute(f"SELECT DISTINCT {p['columna']} FROM {p['tabla']} WHERE {p['columna']} IS NOT NULL "
                    "ORDER BY 1 FETCH FIRST 3 ROWS ONLY")
        return [r[0] for r in cur.fetchall()] + [None]
    return list(_POR_TIPO[p["tipo"]])


def _ejecutar(cur, bloque: str, binds: dict[str, tuple[dict, object]]) -> dict:
    """binds: nombre de bind → (parámetro, valor de entrada). Devuelve OUT/IN OUT por nombre de parámetro + error."""
    vars_ = {}
    for b, (p, v) in binds.items():
        vars_[b] = cur.var(_TIPO_BD.get(p["tipo"], oracledb.DB_TYPE_VARCHAR), 4000)
        vars_[b].setvalue(0, v)
    cur.execute("SAVEPOINT lx")
    try:
        cur.execute(bloque, vars_)
        error = None
    except oracledb.DatabaseError as e:
        err = e.args[0]
        error = (err.code, err.message.splitlines()[0] if err.message else "")
    finally:
        cur.execute("ROLLBACK TO lx")
    salida = {p["nombre"]: vars_[b].getvalue() for b, (p, _) in binds.items() if p["modo"] != "IN"}
    return {**salida, "error": error}


def _legado(codigo: str, unidades: list[str]) -> str:
    traducido, _ = traducir_errores(codigo)
    declaraciones, bloque = partir_declare(traducido)
    if declaraciones is None:
        bloque = f"BEGIN\n{traducido.rstrip()}\nEND;"
    partes = ["DECLARE", "  v_lx_mensaje VARCHAR2(4000);"] + ([declaraciones] if declaraciones else []) + unidades
    return "\n".join(partes + [bloque])


def _md(v) -> str:
    return str(v).replace("|", "¦").replace("\n", " ")


def main(argv: list[str] | None = None) -> int:
    salida, form = Path(argv[0] if argv else sys.argv[1]), (argv[1] if argv else sys.argv[2]).upper()
    cargar_env()
    plan = json.loads((salida / "plan" / f"{form}.json").read_text(encoding="utf-8"))
    paquete = plan.get("paquete")
    if not paquete:
        print(f"{form}: el plan no tiene paquete (¿extraer_paquetes: true en generacion.yaml?)")
        return 1
    f = ADAPTADOR_DOCUMENTO.validate_json((salida / "modelo/formulario" / f"{form}.json").read_text(encoding="utf-8")).artefacto
    carpeta = salida / "plan" / "paquetes"
    con = oracledb.connect(user=os.environ.get("LX_PAQUETES_USUARIO") or os.environ["LX_SOMBRA_USUARIO"],
                           password=os.environ.get("LX_PAQUETES_CONTRASENA") or os.environ["LX_SOMBRA_CONTRASENA"],
                           dsn=os.environ.get("LX_SOMBRA_DSN", "localhost:1522/FREEPDB1"))
    con.autocommit = False
    cur = con.cursor()
    if esquema := os.environ.get("LX_PAQUETES_ESQUEMA"):
        cur.execute(f"ALTER SESSION SET CURRENT_SCHEMA = {esquema}")
    cur.execute("SELECT SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') FROM DUAL")
    duenio = cur.fetchone()[0]

    lineas = [f"# Equivalencia del paquete {paquete} — formulario {form}", "",
              "Generado por `sombra/lx_paquetes.py` (camino legado: código original con la misma traducción del error;",
              f"camino paquete: llamada a {paquete}). Esquema: `{duenio}`.", ""]
    for ext in ("pks", "pkb"):
        texto = (carpeta / f"{paquete}.{ext}").read_text(encoding="utf-8")
        try:
            cur.execute(texto.rstrip().removesuffix("/").rstrip())
        except oracledb.DatabaseError:
            pass  # el error queda en ALL_ERRORS (ORA-24344: compilado con errores)
    cur.execute("SELECT type, line, position, text FROM all_errors WHERE owner = :o AND name = :n ORDER BY type, sequence",
                o=duenio, n=paquete)
    errores = cur.fetchall()
    diferencias = len(errores)
    if errores:
        lineas += ["## Errores de compilación", "", "| Tipo | Línea | Columna | Error |", "|---|---|---|---|"]
        lineas += [f"| {t} | {ln} | {c} | {_md(x)} |" for t, ln, c, x in errores] + [""]
    else:
        unidades = [texto_unidad(i, *traducir_errores(elemento_modelo(f, i).codigo.texto))
                    for i, e in plan["elementos"].items() if e.get("paquete", {}).get("privada")]
        for id_, e in plan["elementos"].items():
            pq = e.get("paquete")
            if not pq or pq.get("privada"):
                continue
            params = pq["parametros"]
            valores = {p["nombre"]: _valores(cur, p) for p in params if p["modo"] != "OUT"}
            legado, _ = bind_items(_legado(elemento_modelo(f, id_).codigo.texto, unidades))
            llamada = f"BEGIN {paquete}.{pq['procedimiento']}(" + ", ".join(f"{p['nombre']} => :{p['nombre']}" for p in params) + "); END;"
            lineas += [f"## `{id_}` → {paquete}.{pq['procedimiento']}", "",
                       "| Caso | Entrada | Legado | Paquete | ¿Coincide? |", "|---|---|---|---|---|"]
            for n, caso in enumerate(casos(params, valores), 1):
                a = _ejecutar(cur, legado, {p["item"].replace(".", "__"): (p, caso.get(p["nombre"])) for p in params})
                b = _ejecutar(cur, llamada, {p["nombre"]: (p, caso.get(p["nombre"])) for p in params})
                ok = iguales(a, b, pq.get("secuencia", False))
                diferencias += not ok
                lineas.append(f"| {n} | {_md(caso)} | {_md(a)} | {_md(b)} | {'sí' if ok else '**NO**'} |")
            lineas.append("")
    con.rollback()
    lineas.append(f"**{diferencias} diferencias.**")
    (carpeta / f"RESULTADOS_PAQUETE_{form}.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"{paquete}: {diferencias} diferencias ({carpeta / f'RESULTADOS_PAQUETE_{form}.md'})")
    return diferencias


if __name__ == "__main__":
    sys.exit(main())
