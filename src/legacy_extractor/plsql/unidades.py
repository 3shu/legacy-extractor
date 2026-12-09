"""Delimitación de unidades PL/SQL por conteo de bloques sobre tokens (sin árbol sintáctico).

La usan el extractor .pld (unidades de nivel superior) y el analizador (variables de paquete).

ponytail: cuenta BEGIN/DECLARE/CASE/END y cuerpos de subprogramas. Techo: subprogramas
externos (`IS LANGUAGE ...`) dentro de paquetes no cierran; no se han visto en Forms.
"""

from __future__ import annotations

from .lexer import Token

TIPO_UNIDAD = {"PROCEDURE": "procedimiento", "FUNCTION": "funcion", "PACKAGE": "paquete_especificacion"}
# Prefijo opcional del texto de ALL_SOURCE / scripts: CREATE OR REPLACE [NON]EDITIONABLE.
_PREFIJO_DDL = frozenset({"CREATE", "OR", "REPLACE", "EDITIONABLE", "NONEDITIONABLE"})


def _sup(t: Token | None) -> str | None:
    return t.texto.upper() if t is not None and t.tipo == "ident" else None


def _nombre(t: Token | None) -> str:
    return "" if t is None else t.texto.strip('"').upper()


def _tok(ts: list[Token], i: int) -> Token | None:
    return ts[i] if 0 <= i < len(ts) else None


def _tiene_cuerpo(ts: list[Token], k: int) -> bool:
    """PROCEDURE/FUNCTION en k: True si sigue IS/AS (cuerpo), False si es solo declaración (`;`)."""
    nivel = 0
    for t in ts[k + 1 :]:
        if t.texto == "(":
            nivel += 1
        elif t.texto == ")":
            nivel -= 1
        elif nivel == 0 and (t.texto == ";" or _sup(t) in ("IS", "AS")):
            return t.texto != ";"
    return False


def fin_unidad(ts: list[Token], i: int, anidadas: set[str]) -> tuple[str, str, int | None]:
    """Unidad que empieza en ts[i] (PROCEDURE/FUNCTION/PACKAGE) -> (tipo, nombre, índice del `;` final).

    El índice es None si la unidad no cierra. Agrega a `anidadas` los subprogramas declarados dentro.
    """
    palabra = _sup(ts[i])
    tipo, j = TIPO_UNIDAD[palabra], i + 1
    if palabra == "PACKAGE" and _sup(_tok(ts, j)) == "BODY":
        tipo, j = "paquete_cuerpo", j + 1
    nombre = _nombre(_tok(ts, j))
    pila: list[str] = ["decl"] if palabra == "PACKAGE" or _tiene_cuerpo(ts, i) else []
    k = j
    while k < len(ts):
        w = _sup(ts[k])
        if not pila:  # declaración sin cuerpo o unidad ya cerrada: termina en el `;`
            if ts[k].texto == ";":
                return tipo, nombre, k
        elif w in ("PROCEDURE", "FUNCTION"):
            anidadas.add(_nombre(_tok(ts, k + 1)))
            if _tiene_cuerpo(ts, k):
                pila.append("decl")
        elif w == "DECLARE":
            pila.append("decl")
        elif w == "BEGIN":
            if pila[-1] == "decl":
                pila[-1] = "bloque"  # el BEGIN del subprograma o de la inicialización del paquete
            else:
                pila.append("bloque")
        elif w == "CASE" and _sup(_tok(ts, k - 1)) != "END":
            pila.append("case")
        elif w == "END":
            sig = _sup(_tok(ts, k + 1))
            if sig in ("IF", "LOOP", "CASE"):
                k += 1
            if sig not in ("IF", "LOOP"):
                pila.pop()
        k += 1
    return tipo, nombre, None


def delimitar(ts: list[Token]) -> tuple[list[tuple[str, str, int, int | None]], set[str], list[int]]:
    """Unidades de nivel superior.

    Devuelve (unidades, anidadas, lineas_sueltas): cada unidad es (tipo, nombre, índice del
    token inicial, índice del `;` final o None si no cierra); `anidadas` son los nombres de los
    subprogramas declarados dentro de paquetes; `lineas_sueltas`, líneas con código fuera de
    toda unidad.
    """
    unidades: list[tuple[str, str, int, int | None]] = []
    anidadas: set[str] = set()
    sueltas: list[int] = []
    i = 0
    while i < len(ts):
        if _sup(ts[i]) not in TIPO_UNIDAD:
            if not sueltas or sueltas[-1] != ts[i].linea:
                sueltas.append(ts[i].linea)
            i += 1
            continue
        tipo, nombre, fin = fin_unidad(ts, i, anidadas)
        unidades.append((tipo, nombre, i, fin))
        i = len(ts) if fin is None else fin + 1
    anidadas.discard("")
    return unidades, anidadas, sueltas


def variables_paquete(ts: list[Token]) -> list[Token]:
    """Variables de la parte declarativa de un paquete (especificación o cuerpo), fuera de los
    subprogramas. Guardan estado por sesión. Lista vacía si el texto no es un paquete.

    No cuentan: CONSTANT, EXCEPTION, TYPE, SUBTYPE, CURSOR, PRAGMA ni declaraciones de subprogramas.
    """
    k = 0
    while _sup(_tok(ts, k)) in _PREFIJO_DDL:
        k += 1
    if _sup(_tok(ts, k)) != "PACKAGE":
        return []
    while k < len(ts) and _sup(ts[k]) not in ("IS", "AS"):
        k += 1
    k += 1
    variables: list[Token] = []
    while k < len(ts):
        w = _sup(ts[k])
        if w in ("BEGIN", "END"):
            break
        if w in ("PROCEDURE", "FUNCTION"):
            fin = fin_unidad(ts, k, set())[2]
            if fin is None:
                break
            k = fin + 1
            continue
        fin, nivel = k, 0
        while fin < len(ts) and not (ts[fin].texto == ";" and nivel == 0):
            nivel += (ts[fin].texto == "(") - (ts[fin].texto == ")")
            fin += 1
        if (
            ts[k].tipo == "ident"
            and w not in ("TYPE", "SUBTYPE", "CURSOR", "PRAGMA")
            and _sup(_tok(ts, k + 1)) not in ("CONSTANT", "EXCEPTION")
        ):
            variables.append(ts[k])
        k = fin + 1
    return variables
