"""Lexer PL/SQL con el dialecto de Oracle Forms.

Reconoce comentarios (`--`, `/* */`), cadenas (`'..''..'`, `N'..'`, `q'[..]'` con cualquier
delimitador), identificadores entre comillas, variables de enlace de Forms
(`:BLOQUE.ITEM`, `:GLOBAL.X`, `:SYSTEM.X`, `:PARAMETER.X`), números, identificadores y
operadores. Nunca lanza excepciones: una cadena o comentario sin cerrar se toma hasta el
final del texto (el código de los triggers puede venir incompleto).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Cierre de los delimitadores de q'X...X'; cualquier otro carácter se cierra consigo mismo.
_CIERRE_Q = {"[": "]", "{": "}", "(": ")", "<": ">"}

_PATRON = re.compile(
    r"""
    (?P<espacio>\s+)
  | (?P<comentario>--[^\n]*|/\*.*?(?:\*/|\Z))
  | (?P<qcadena>[nN]?[qQ]')
  | (?P<cadena>[nN]?'(?:[^']|'')*(?:'|\Z))
  | (?P<qident>"[^"]*(?:"|\Z))
  | (?P<bind>:[^\W\d][\w$#]*(?:\.[^\W\d][\w$#]*)*)
  | (?P<numero>(?:\d+(?:\.(?!\.)\d*)?|\.\d+)(?:[eE][+-]?\d+)?[fFdD]?)
  | (?P<ident>[^\W\d][\w$#]*)
  | (?P<op>:=|=>|\|\||<>|!=|\^=|~=|<=|>=|\.\.|<<|>>|\*\*|.)
    """,
    re.VERBOSE | re.DOTALL,
)


@dataclass(frozen=True, slots=True)
class Token:
    tipo: str  # espacio | comentario | cadena | qident | bind | numero | ident | op
    texto: str  # texto exacto del código fuente
    linea: int  # 1 = primera línea del bloque
    columna: int  # 1 = primera columna
    valor: str | None = None  # contenido de una cadena, sin comillas ni escapes


def _fin_qcadena(texto: str, inicio: int) -> int:
    """Posición tras el cierre de q'X...X' (inicio apunta al delimitador X)."""
    if inicio >= len(texto):
        return len(texto)
    cierre = _CIERRE_Q.get(texto[inicio], texto[inicio]) + "'"
    fin = texto.find(cierre, inicio + 1)
    return len(texto) if fin < 0 else fin + 2


def tokenizar(texto: str) -> list[Token]:
    tokens: list[Token] = []
    pos, linea, inicio_linea = 0, 1, 0
    while pos < len(texto):
        m = _PATRON.match(texto, pos)
        tipo = m.lastgroup
        fin = m.end()
        valor = None
        if tipo == "qcadena":
            delim = fin
            fin = _fin_qcadena(texto, delim)
            tipo = "cadena"
            valor = texto[delim + 1 : max(delim + 1, fin - 2)]
        elif tipo == "cadena":
            cuerpo = texto[pos:fin].lstrip("nN")[1:]
            valor = (cuerpo[:-1] if cuerpo.endswith("'") else cuerpo).replace("''", "'")
        lexema = texto[pos:fin]
        tokens.append(Token(tipo, lexema, linea, pos - inicio_linea + 1, valor))
        saltos = lexema.count("\n")
        if saltos:
            linea += saltos
            inicio_linea = pos + lexema.rfind("\n") + 1
        pos = fin
    return tokens


def significativos(texto: str) -> list[Token]:
    """Tokens sin espacios ni comentarios."""
    return [t for t in tokenizar(texto) if t.tipo not in ("espacio", "comentario")]
