"""Extracción determinista de triggers y unidades a un paquete de BD `LX_<FORM>` (paso 12e).

Módulo puro (sin red): selecciona lo que solo trabaja con datos, calcula la firma, traduce el
patrón de error de Forms (MESSAGE + RAISE FORM_TRIGGER_FAILURE) y arma el texto `.pks/.pkb`.
Diseño en `docs/superpowers/specs/2026-12-11-extraccion-paquetes-design.md`.
"""

from __future__ import annotations

import hashlib

from legacy_extractor.plsql.lexer import Token, tokenizar

MAX_IDENT = 30
_RAISE_APP = "RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje)"
_ABREN = {"BEGIN", "IF", "LOOP", "CASE"}
_CORTAN = {"ELSE", "ELSIF", "WHEN", "EXCEPTION"}


def nombre_corto(nombre: str) -> str:
    """Nombre en mayúsculas de ≤ 30 caracteres: si se pasa, 25 + `_` + 4 hex del sha1 del nombre completo."""
    n = nombre.upper()
    if len(n) <= MAX_IDENT:
        return n
    return n[:25] + "_" + hashlib.sha1(n.encode()).hexdigest()[:4].upper()


def tipo_plsql(tipo_dato: str | None) -> str:
    t = (tipo_dato or "").upper()
    if t in ("INT", "INTEGER", "MONEY") or "NUMBER" in t:
        return "NUMBER"
    if t in ("DATE", "DATETIME"):
        return "DATE"
    return "VARCHAR2"


def _palabra(t: Token) -> str | None:
    return t.texto.upper() if t.tipo == "ident" else None


def _es_raise_ftf(sig: list[Token], i: int) -> bool:
    return _palabra(sig[i]) == "RAISE" and i + 1 < len(sig) and _palabra(sig[i + 1]) == "FORM_TRIGGER_FAILURE"


def _cierre(sig: list[Token], abre: int) -> int | None:
    """Índice del `)` que cierra el `(` en `abre`."""
    nivel = 0
    for j in range(abre, len(sig)):
        if sig[j].texto == "(":
            nivel += 1
        elif sig[j].texto == ")":
            nivel -= 1
            if nivel == 0:
                return j
    return None


def _raise_en_mismo_nivel(sig: list[Token], desde: int) -> bool:
    """¿Hay un RAISE FORM_TRIGGER_FAILURE en la misma secuencia de sentencias a partir de `desde`?"""
    nivel = 0
    for j in range(desde, len(sig)):
        p = _palabra(sig[j])
        tras_end = j > 0 and _palabra(sig[j - 1]) == "END"
        if p == "END":
            if nivel == 0:
                return False
            nivel -= 1
        elif p in _ABREN and not tras_end:
            nivel += 1
        elif nivel == 0 and p in _CORTAN:
            return False
        elif nivel == 0 and _es_raise_ftf(sig, j):
            return True
    return False


def traducir_errores(codigo: str) -> tuple[str, bool] | None:
    """`MESSAGE(x)` → `v_lx_mensaje := x`; `RAISE FORM_TRIGGER_FAILURE` → RAISE_APPLICATION_ERROR(-20000, …).

    Devuelve (código traducido, si usa `v_lx_mensaje`), o None si algún MESSAGE no va seguido de un
    RAISE FORM_TRIGGER_FAILURE en su misma secuencia de sentencias (mensaje informativo).
    Cadenas y comentarios quedan intactos (se trabaja sobre tokens).
    """
    tokens = tokenizar(codigo)
    pos = [k for k, t in enumerate(tokens) if t.tipo not in ("espacio", "comentario")]
    sig = [tokens[k] for k in pos]
    reemplazos: list[tuple[int, int, str]] = []  # (token inicial, token final inclusive, texto) en `tokens`
    i = 0
    while i < len(sig):
        p = _palabra(sig[i])
        previo_punto = i > 0 and sig[i - 1].texto == "."
        if p == "MESSAGE" and not previo_punto and i + 1 < len(sig) and sig[i + 1].texto == "(":
            fin = _cierre(sig, i + 1)
            if fin is None:
                return None
            # Primer argumento: hasta la primera coma de nivel superior.
            nivel, corte = 0, fin
            for j in range(i + 2, fin):
                if sig[j].texto == "(":
                    nivel += 1
                elif sig[j].texto == ")":
                    nivel -= 1
                elif sig[j].texto == "," and nivel == 0:
                    corte = j
                    break
            arg = "".join(t.texto for t in tokens[pos[i + 1] + 1 : pos[corte]]).strip()
            punto_y_coma = next((j for j in range(fin + 1, len(sig)) if sig[j].texto == ";"), None)
            if punto_y_coma is None or not _raise_en_mismo_nivel(sig, punto_y_coma + 1):
                return None
            reemplazos.append((pos[i], pos[fin], "v_lx_mensaje := " + arg))
            i = fin + 1
        elif _es_raise_ftf(sig, i):
            reemplazos.append((pos[i], pos[i + 1], _RAISE_APP))
            i += 2
        else:
            i += 1
    if not reemplazos:
        return codigo, False
    partes, k = [], 0
    for ini, fin, texto in reemplazos:
        partes.append("".join(t.texto for t in tokens[k:ini]))
        partes.append(texto)
        k = fin + 1
    partes.append("".join(t.texto for t in tokens[k:]))
    return "".join(partes), True
