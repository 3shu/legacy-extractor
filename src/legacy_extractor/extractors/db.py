"""Base de datos (paso 6), en dos tiempos:

1. `db-extraer` (única parte con red; oracledb en modo thin): lee el diccionario de datos y
   escribe una instantánea por esquema, `<ESQUEMA>.lxbd.json`, ordenada y sin marcas de tiempo
   (misma BD -> mismos bytes). Credenciales solo por variables de entorno (LX_DB_USER,
   LX_DB_PASSWORD, LX_DB_DSN), o por un `.env` en la carpeta actual si no están definidas.
2. `ExtractorBd` (sin red): instantánea -> un `ObjetoBD` por objeto. La instantánea puede
   generarse en el cliente y analizarse después, se cachea por sha256 como cualquier archivo y
   las pruebas no necesitan BD.

Vistas del diccionario: DBA_* si el usuario puede leerlas (SELECT ANY DICTIONARY o
SELECT_CATALOG_ROLE); si no, ALL_*, que solo muestran los objetos sobre los que el usuario tiene
privilegios (se avisa). Solo consultas SELECT: no modifica nada en la BD.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from decimal import Decimal
from pathlib import Path

from ..model import Artefacto, Codigo, ColumnaTabla, Dependencia, NoExtraido, ObjetoBD, Origen, Restriccion
from ..plsql.analyzer import analizar

log = logging.getLogger("legacy_extractor")

FORMATO = "legacy-extractor/bd"
VERSION_FORMATO = 1

_TIPOS = {
    "TABLE": "tabla", "VIEW": "vista", "PACKAGE": "paquete", "PACKAGE BODY": "cuerpo_paquete",
    "PROCEDURE": "procedimiento", "FUNCTION": "funcion", "TRIGGER": "trigger", "TYPE": "tipo",
    "TYPE BODY": "cuerpo_tipo", "SEQUENCE": "secuencia", "SYNONYM": "sinonimo",
}
_EN = ", ".join(f"'{t}'" for t in _TIPOS)

# {v} = DBA o ALL. Todas ordenadas: la instantánea es determinista.
CONSULTAS = {
    "objetos": f"""SELECT object_type, object_name, status FROM {{v}}_objects
        WHERE owner = :e AND object_type IN ({_EN}) AND object_name NOT LIKE 'BIN$%'
        ORDER BY object_type, object_name""",
    "fuente": "SELECT type, name, line, text FROM {v}_source WHERE owner = :e ORDER BY type, name, line",
    "columnas": """SELECT table_name, column_id, column_name, data_type, char_length, char_used,
        data_precision, data_scale, nullable, data_default FROM {v}_tab_columns
        WHERE owner = :e ORDER BY table_name, column_id""",
    "restricciones": """SELECT table_name, constraint_name, constraint_type, search_condition, delete_rule, status
        FROM {v}_constraints WHERE owner = :e AND constraint_type IN ('P', 'U', 'R', 'C')
        ORDER BY table_name, constraint_name""",
    "columnas_restriccion": """SELECT constraint_name, column_name FROM {v}_cons_columns
        WHERE owner = :e ORDER BY constraint_name, position, column_name""",
    "referencias": """SELECT c.constraint_name, r.owner AS r_owner, r.table_name AS r_table, rc.column_name AS r_column
        FROM {v}_constraints c
        JOIN {v}_constraints r ON r.owner = c.r_owner AND r.constraint_name = c.r_constraint_name
        JOIN {v}_cons_columns rc ON rc.owner = r.owner AND rc.constraint_name = r.constraint_name
        WHERE c.owner = :e AND c.constraint_type = 'R' ORDER BY c.constraint_name, rc.position""",
    "triggers": """SELECT trigger_name, trigger_type, triggering_event, table_owner, table_name,
        base_object_type, status, when_clause FROM {v}_triggers WHERE owner = :e ORDER BY trigger_name""",
    "vistas": "SELECT view_name, text FROM {v}_views WHERE owner = :e ORDER BY view_name",
    "secuencias": """SELECT sequence_name, min_value, max_value, increment_by, cycle_flag, order_flag, cache_size
        FROM {v}_sequences WHERE sequence_owner = :e ORDER BY sequence_name""",
    "sinonimos": """SELECT synonym_name, table_owner, table_name, db_link FROM {v}_synonyms
        WHERE owner = :e ORDER BY synonym_name""",
    "dependencias": """SELECT name, type, referenced_owner, referenced_name, referenced_type, referenced_link_name
        FROM {v}_dependencies WHERE owner = :e
        AND NOT (referenced_owner = 'SYS' AND referenced_name IN ('STANDARD', 'DBMS_STANDARD', 'SYS_STUB_FOR_PURITY_ANALYSIS'))
        ORDER BY type, name, referenced_owner, referenced_name, referenced_type""",
}


# --------------------------------------------------------------------------- 1. db-extraer


def _valor(v):
    if isinstance(v, Decimal):  # números exactos (p. ej. MAX_VALUE de 28 dígitos)
        return int(v) if v == v.to_integral_value() else str(v)
    return v


def credenciales() -> tuple[str, str, str]:
    """(usuario, contraseña, dsn) de LX_DB_*; si faltan, se buscan en ./.env."""
    valores = {k: os.environ.get(k) for k in ("LX_DB_USER", "LX_DB_PASSWORD", "LX_DB_DSN")}
    env = Path(".env")
    if not all(valores.values()) and env.is_file():
        for linea in env.read_text(encoding="utf-8").splitlines():
            clave, _, valor = linea.partition("=")
            if clave.strip() in valores and not valores[clave.strip()]:
                valores[clave.strip()] = valor.strip()
    faltan = [k for k, v in valores.items() if not v]
    if faltan:
        raise RuntimeError(f"Faltan variables de entorno: {', '.join(faltan)} (ver .env.example)")
    return valores["LX_DB_USER"], valores["LX_DB_PASSWORD"], valores["LX_DB_DSN"]


def instantanea(con, esquema: str) -> dict:
    """Diccionario de datos de un esquema, listo para json.dumps."""
    cur = con.cursor()
    try:
        cur.execute("SELECT 1 FROM dba_objects WHERE ROWNUM = 1")
        cur.fetchall()
        vistas = "DBA"
    except Exception:  # sin privilegio sobre DBA_*: ORA-00942
        vistas = "ALL"
    datos: dict = {
        "formato": FORMATO, "version_formato": VERSION_FORMATO, "esquema": esquema,
        "version_bd": con.version, "vistas_diccionario": vistas,
    }
    for clave, sql in CONSULTAS.items():
        cur.execute(sql.format(v=vistas), e=esquema)
        cols = [d[0].lower() for d in cur.description]
        datos[clave] = [{c: _valor(v) for c, v in zip(cols, fila)} for fila in cur]
    # La fuente llega línea por línea: se une por objeto.
    unida: dict[tuple[str, str], list[str]] = {}
    for f in datos.pop("fuente"):
        unida.setdefault((f["type"], f["name"]), []).append(f["text"] or "")
    datos["fuente"] = [{"type": t, "name": n, "texto": "".join(ls)} for (t, n), ls in unida.items()]
    return datos


def serializar(datos: dict) -> str:
    return json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def extraer_esquemas(salida: Path, esquemas: list[str]) -> int:
    """Comando db-extraer: una instantánea por esquema. Un esquema que falla no detiene el resto."""
    import oracledb  # solo aquí: el resto de la herramienta no necesita el controlador

    oracledb.defaults.fetch_decimals = True
    usuario, clave, dsn = credenciales()
    salida.mkdir(parents=True, exist_ok=True)
    fallos = 0
    try:
        con = oracledb.connect(user=usuario, password=clave, dsn=dsn)
    except oracledb.Error as e:
        print(f"Error: no se pudo conectar a {dsn}: {e}", file=sys.stderr)
        return 2
    with con:
        print(f"Conectado a {dsn} (Oracle {con.version}) como {usuario}")
        for esquema in esquemas:
            try:
                datos = instantanea(con, esquema)
            except Exception as e:
                fallos += 1
                print(f"  ERROR {esquema}: {type(e).__name__}: {e}", file=sys.stderr)
                continue
            if not datos["objetos"]:
                fallos += 1
                print(f"  ERROR {esquema}: sin objetos visibles (¿existe el esquema? ¿privilegios?); no se escribe", file=sys.stderr)
                continue
            if datos["vistas_diccionario"] == "ALL":
                print(f"  AVISO {esquema}: sin acceso a DBA_*; con ALL_* solo se ven los objetos con privilegio", file=sys.stderr)
            destino = salida / f"{esquema}.lxbd.json"
            destino.write_text(serializar(datos), encoding="utf-8")
            print(f"  {esquema}: {len(datos['objetos'])} objetos -> {destino}")
    return 1 if fallos else 0


# --------------------------------------------------------------------------- 2. extractor


_NO_NULO_SISTEMA = re.compile(r'^\s*"[^"]+"\s+IS\s+NOT\s+NULL\s*$', re.IGNORECASE)
_ENVUELTO = re.compile(r"\bwrapped\s*$", re.IGNORECASE)
_TIPO_RESTRICCION = {"P": "pk", "U": "uk", "R": "fk", "C": "check"}
_BIND_TRIGGER = (":NEW.", ":OLD.", ":PARENT.")


def _agrupar(filas: list[dict], *claves: str) -> dict:
    grupos: dict = {}
    for f in filas:
        grupos.setdefault(tuple(f[k] for k in claves) if len(claves) > 1 else f[claves[0]], []).append(f)
    return grupos


def _calificado(esquema: str, duenio: str | None, nombre: str) -> str:
    return nombre if not duenio or duenio == esquema else f"{duenio}.{nombre}"


class ExtractorBd:
    nombre = "bd"
    version = "1"
    tipos_archivo = ("bd",)

    def extraer(self, ruta: Path, relativa: str, sha256: str) -> list[Artefacto]:
        s = json.loads(ruta.read_text(encoding="utf-8"))
        if s.get("formato") != FORMATO or s.get("version_formato") != VERSION_FORMATO:
            raise ValueError(f"no es una instantánea {FORMATO} v{VERSION_FORMATO}")
        esq = s["esquema"]
        fuente = {(f["type"], f["name"]): f["texto"] for f in s["fuente"]}
        # Rutinas del esquema: sus llamadas sin calificar son `llamada`, no `desconocido`.
        locales = frozenset(n for t, n in fuente if t in ("PROCEDURE", "FUNCTION", "PACKAGE"))
        columnas = _agrupar(s["columnas"], "table_name")
        restricciones = _agrupar(s["restricciones"], "table_name")
        cols_restr = _agrupar(s["columnas_restriccion"], "constraint_name")
        referencias = _agrupar(s["referencias"], "constraint_name")
        dependencias = _agrupar(s["dependencias"], "type", "name")
        triggers = {t["trigger_name"]: t for t in s["triggers"]}
        vistas = {v["view_name"]: v["text"] for v in s["vistas"]}
        secuencias = {q["sequence_name"]: q for q in s["secuencias"]}
        sinonimos = {q["synonym_name"]: q for q in s["sinonimos"]}
        origen = Origen(fuente="bd", archivo=relativa, sha256=sha256)

        objetos = []
        for o in s["objetos"]:
            tipo_ora, nombre = o["object_type"], o["object_name"]
            tipo = _TIPOS[tipo_ora]
            ne: list[NoExtraido] = []
            props: dict[str, str] = {}
            texto = vistas.get(nombre) if tipo == "vista" else fuente.get((tipo_ora, nombre))
            codigo = None
            if texto is not None and tipo != "vista" and _ENVUELTO.search(texto.split("\n", 1)[0]):
                props["envuelto"] = "si"
                ne.append(NoExtraido(campo="codigo", razon="código envuelto (wrap) en la BD: no legible"))
            elif texto is not None:
                hallazgos = analizar(texto, locales)
                if tipo == "trigger":  # :NEW/:OLD son columnas de la fila, no ítems de Forms
                    hallazgos = [h for h in hallazgos if not h.simbolo.upper().startswith(_BIND_TRIGGER)]
                codigo = Codigo(texto=texto, lineas=texto.count("\n") + 1, linea_inicio_archivo=None, hallazgos=hallazgos)
            elif tipo in ("vista", "paquete", "cuerpo_paquete", "procedimiento", "funcion", "trigger", "tipo", "cuerpo_tipo"):
                ne.append(NoExtraido(campo="codigo", razon="sin texto en el diccionario (¿privilegios sobre el objeto?)"))

            tabla_trigger = None
            if tipo == "trigger" and (t := triggers.get(nombre)):
                if t["table_name"]:
                    tabla_trigger = _calificado(esq, t["table_owner"], t["table_name"])
                props |= {"momento": t["trigger_type"], "evento": t["triggering_event"],
                          "objeto_base": t["base_object_type"], "habilitado": str(t["status"] == "ENABLED").lower()}
                if t["when_clause"]:
                    props["condicion"] = t["when_clause"]
            if tipo == "secuencia" and (q := secuencias.get(nombre)):
                props |= {"minimo": str(q["min_value"]), "maximo": str(q["max_value"]), "incremento": str(q["increment_by"]),
                          "ciclo": q["cycle_flag"], "orden": q["order_flag"], "cache": str(q["cache_size"])}
            if tipo == "sinonimo" and (q := sinonimos.get(nombre)):
                props["objetivo"] = _calificado(esq, q["table_owner"], q["table_name"]) + (f"@{q['db_link']}" if q["db_link"] else "")

            objetos.append(ObjetoBD(
                id=f"objeto_bd:{tipo}:{esq}.{nombre}", nombre=nombre, esquema=esq, tipo_objeto=tipo,
                origen=origen, confianza="media" if ne else "alta", fuentes_usadas=["bd"],
                version_herramienta_oracle=s.get("version_bd"), estado=o["status"], codigo=codigo,
                columnas=[self._columna(c) for c in columnas.get(nombre, [])] if tipo in ("tabla", "vista") else [],
                restricciones=[
                    r for c in restricciones.get(nombre, []) if tipo == "tabla"
                    and (r := self._restriccion(esq, c, cols_restr, referencias)) is not None
                ],
                tabla_trigger=tabla_trigger, propiedades=props,
                dependencias=[
                    Dependencia(tipo=d["referenced_type"], esquema=d["referenced_owner"],
                                nombre=d["referenced_name"] + (f"@{d['referenced_link_name']}" if d["referenced_link_name"] else ""))
                    for d in dependencias.get((tipo_ora, nombre), [])
                ],
                no_extraido=ne,
            ))
        return objetos

    @staticmethod
    def _columna(c: dict) -> ColumnaTabla:
        defecto = (c["data_default"] or "").strip() or None
        return ColumnaTabla(
            nombre=c["column_name"], tipo_dato=c["data_type"],
            longitud=c["char_length"] if c["char_used"] in ("B", "C") else None,
            precision=c["data_precision"], escala=c["data_scale"], nulo=c["nullable"] == "Y", valor_defecto=defecto,
        )

    @staticmethod
    def _restriccion(esq: str, c: dict, cols: dict, refs: dict) -> Restriccion | None:
        condicion = c["search_condition"]
        if c["constraint_type"] == "C" and condicion and _NO_NULO_SISTEMA.match(condicion):
            return None  # NOT NULL de columna: ya está en ColumnaTabla.nulo
        ref = refs.get(c["constraint_name"], [])
        return Restriccion(
            nombre=c["constraint_name"], tipo=_TIPO_RESTRICCION[c["constraint_type"]],
            columnas=[x["column_name"] for x in cols.get(c["constraint_name"], [])],
            tabla_referenciada=_calificado(esq, ref[0]["r_owner"], ref[0]["r_table"]) if ref else None,
            columnas_referenciadas=[x["r_column"] for x in ref],
            condicion=condicion if c["constraint_type"] == "C" else None,
            regla_borrado=c["delete_rule"] if c["constraint_type"] == "R" else None,
        )
