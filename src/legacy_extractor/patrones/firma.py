"""Plantillas de tokens ("firmas") para reconocer código PL/SQL de Forms.

Una firma es texto PL/SQL que se tokeniza con `plsql.lexer`; los tokens se comparan sin distinguir
mayúsculas (salvo las cadenas). Elementos especiales:

    {x}            un identificador (también "entre comillas")
    {x:bind}       una variable de enlace (:BLOQUE.ITEM, :GLOBAL.X, ...)
    {x:cadena}     un literal de cadena
    {x:numero}     un literal numérico
    {x:valor}      bind, cadena, número o USER/SYSDATE/NULL/TRUE/FALSE
    {x:rutina}     un identificador que no es palabra clave ni built-in de Forms
    {x:llamada}    un identificador que no es palabra clave (rutina o built-in), o NULL
    {x:token}      cualquier token
    {x=A|B|C}      uno de esos identificadores (se captura cuál)
    {x*}           uno o más tokens con paréntesis balanceados, sin ";" ni SELECT/INSERT/UPDATE/DELETE/MERGE
    [? ... ?]      bloque opcional
    [+ ... +]      bloque que se repite una o más veces
    [* ... *]      bloque que se repite cero o más veces

Un nombre de captura repetido fuera de una repetición exige el mismo texto (sin distinguir mayúsculas).
Dentro de una repetición las capturas se acumulan en listas.

La coincidencia es ESTRICTA: la firma debe cubrir todos los tokens del código. `coincidir` devuelve las
capturas o None, y siempre el índice del token más lejano alcanzado (para `patron_parcial`).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from functools import cache

import yaml

from ..plsql.analyzer import PALABRAS_CLAVE
from ..plsql.lexer import Token, significativos

TIPOS_CAPTURA = ("ident", "bind", "cadena", "numero", "valor", "rutina", "llamada", "token")
_VALORES = frozenset({"USER", "SYSDATE", "NULL", "TRUE", "FALSE"})
_PROHIBIDOS_LISTA = frozenset({";", "SELECT", "INSERT", "UPDATE", "DELETE", "MERGE"})
_MAX_PASOS = 200_000  # tope de la búsqueda con retroceso por código (evita explosiones con listas)


@cache
def builtins() -> frozenset[str]:
    from importlib import resources

    datos = yaml.safe_load(resources.files("legacy_extractor.data").joinpath("builtins.yaml").read_text(encoding="utf-8"))
    nombres = {k.upper() for k in datos["builtins"] if not any(c in k for c in "*?[")}
    return frozenset(nombres | {x.upper() for x in datos.get("ignorar", [])})


class ErrorFirma(ValueError):
    pass


@dataclass(frozen=True)
class Lit:
    tipo: str
    texto: str  # en mayúsculas salvo cadenas


@dataclass(frozen=True)
class Cap:
    nombre: str
    tipo: str = "ident"
    opciones: frozenset[str] | None = None


@dataclass(frozen=True)
class Lista:
    nombre: str


@dataclass(frozen=True)
class Grupo:
    elementos: tuple
    minimo: int  # 0 opcional/cero o más, 1 una o más
    maximo: int | None  # 1 opcional, None sin límite


@dataclass
class Firma:
    texto: str
    elementos: tuple

    def capturas(self) -> set[str]:
        def nombres(els):
            for e in els:
                if isinstance(e, (Cap, Lista)):
                    yield e.nombre
                elif isinstance(e, Grupo):
                    yield from nombres(e.elementos)

        return set(nombres(self.elementos))

    def nombrados(self) -> set[str]:
        """Palabras que la firma nombra (literales y opciones): un built-in de riesgo alto solo se acepta así."""
        def palabras(els):
            for e in els:
                if isinstance(e, Lit):
                    yield e.texto
                elif isinstance(e, Cap) and e.opciones:
                    yield from e.opciones
                elif isinstance(e, Cap) and e.tipo == "valor":
                    yield from _VALORES  # {x:valor} admite USER/SYSDATE por definición
                elif isinstance(e, Grupo):
                    yield from palabras(e.elementos)

        return set(palabras(self.elementos))


def _clave(t: Token) -> str:
    return t.texto if t.tipo == "cadena" else t.texto.upper()


def compilar(texto: str) -> Firma:
    toks = significativos(texto)
    pos = 0

    def error(msg: str) -> ErrorFirma:
        t = toks[min(pos, len(toks) - 1)] if toks else None
        donde = f" (línea {t.linea}, columna {t.columna})" if t else ""
        return ErrorFirma(f"firma inválida{donde}: {msg}")

    def es(i: int, *textos: str) -> bool:
        return all(i + k < len(toks) and toks[i + k].texto == x for k, x in enumerate(textos))

    def secuencia(cierre: str | None) -> tuple:
        nonlocal pos
        els = []
        while pos < len(toks):
            if cierre and es(pos, cierre, "]"):
                pos += 2
                return tuple(els)
            if toks[pos].texto == "[" and pos + 1 < len(toks) and toks[pos + 1].texto in "?+*":
                marca = toks[pos + 1].texto
                pos += 2
                interior = secuencia(marca)
                if not interior:
                    raise error("bloque vacío")
                els.append(Grupo(interior, 1 if marca == "+" else 0, 1 if marca == "?" else None))
            elif toks[pos].texto == "{":
                els.append(captura())
            elif toks[pos].texto == "?":
                raise error("'?' fuera de un bloque [? ... ?]")
            else:
                t = toks[pos]
                els.append(Lit(t.tipo, _clave(t)))
                pos += 1
        if cierre:
            raise error(f"falta cerrar el bloque '[{cierre}'")
        return tuple(els)

    def captura():
        nonlocal pos
        fin = next((j for j in range(pos, len(toks)) if toks[j].texto == "}"), None)
        if fin is None:
            raise error("falta '}'")
        partes = [t.texto for t in toks[pos + 1 : fin]]
        pos = fin + 1
        if not partes or not partes[0].replace("_", "a").isalnum():
            raise error("captura sin nombre")
        nombre, resto = partes[0].lower(), partes[1:]
        if resto == ["*"]:
            return Lista(nombre)
        if not resto:
            return Cap(nombre)
        if len(resto) == 1 and resto[0].startswith(":") and resto[0][1:].lower() in TIPOS_CAPTURA:
            return Cap(nombre, resto[0][1:].lower())  # el lexer lee ":tipo" como un bind
        if resto[0] == "=" and len(resto) >= 2:
            opciones = [x.upper() for x in resto[1:] if x != "|"]
            if len(opciones) != (len(resto)) // 2 or any(x == "|" for x in resto[1::2]):
                raise error(f"opciones mal escritas en {{{nombre}=...}}")
            return Cap(nombre, "token", frozenset(opciones))
        raise error(f"captura desconocida {{{' '.join(partes)}}}")

    els = secuencia(None)
    if not els:
        raise error("firma vacía")
    return Firma(texto, els)


def _acepta(c: Cap, t: Token) -> bool:
    u = t.texto.upper()
    if c.opciones is not None:
        return t.tipo == "ident" and u in c.opciones
    match c.tipo:
        case "ident":
            return t.tipo in ("ident", "qident")
        case "bind" | "cadena" | "numero":
            return t.tipo == c.tipo
        case "valor":
            return t.tipo in ("bind", "cadena", "numero") or (t.tipo == "ident" and u in _VALORES)
        case "rutina":
            return t.tipo == "ident" and u not in PALABRAS_CLAVE and u not in builtins()
        case "llamada":
            return t.tipo == "ident" and (u not in PALABRAS_CLAVE or u == "NULL")
        case _:
            return True


@dataclass
class _Busqueda:
    toks: list[Token]
    lejos: int = 0
    pasos: int = 0
    agotada: bool = False


def coincidir(firma: Firma, codigo: str | list[Token]) -> tuple[dict | None, int]:
    """(capturas, índice del token más lejano alcanzado). Capturas = None si no cubre todo el código."""
    toks = significativos(codigo) if isinstance(codigo, str) else codigo
    b = _Busqueda(toks)
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 50_000))  # ponytail: búsqueda recursiva, ~4 marcos por token

    def seq(els: tuple, i: int, k: int, cap: dict, rep: bool, cont) -> dict | None:
        b.pasos += 1
        if b.pasos > _MAX_PASOS:
            b.agotada = True
            return None
        b.lejos = max(b.lejos, i)
        if k == len(els):
            return cont(i, cap)
        e = els[k]
        if isinstance(e, Lit):
            if i < len(toks) and _clave(toks[i]) == e.texto and (toks[i].tipo == e.tipo or e.tipo != "cadena"):
                return seq(els, i + 1, k + 1, cap, rep, cont)
            return None
        if isinstance(e, Cap):
            if i >= len(toks) or not _acepta(e, toks[i]):
                return None
            nuevo = _poner(cap, e.nombre, toks[i].texto, rep)
            return None if nuevo is None else seq(els, i + 1, k + 1, nuevo, rep, cont)
        if isinstance(e, Lista):
            prof, j = 0, i
            while j < len(toks):
                t = toks[j]
                if t.texto.upper() in _PROHIBIDOS_LISTA and t.tipo in ("op", "ident"):
                    return None
                prof += (t.texto == "(") - (t.texto == ")")
                if prof < 0:
                    return None
                j += 1
                if prof == 0:
                    nuevo = _poner(cap, e.nombre, " ".join(x.texto for x in toks[i:j]), rep)
                    r = None if nuevo is None else seq(els, j, k + 1, nuevo, rep, cont)
                    if r is not None:
                        return r
            return None
        # Grupo
        def tras_grupo(veces: int):
            def siguiente(j: int, c: dict):
                if e.maximo is None or veces + 1 < e.maximo:
                    if j > i0[veces]:  # evita bucles sin consumir
                        r = intento(veces + 1, j, c)
                        if r is not None:
                            return r
                if veces + 1 >= e.minimo:
                    return seq(els, j, k + 1, c, rep, cont)
                return None

            return siguiente

        i0: dict[int, int] = {}

        def intento(veces: int, j: int, c: dict):
            i0[veces] = j
            return seq(e.elementos, j, 0, c, rep or e.maximo != 1, tras_grupo(veces))

        r = intento(0, i, cap)
        if r is None and e.minimo == 0:
            r = seq(els, i, k + 1, cap, rep, cont)
        return r

    res = seq(firma.elementos, 0, 0, {}, False, lambda i, c: c if i == len(toks) else None)
    return res, b.lejos


def _poner(cap: dict, nombre: str, valor: str, rep: bool) -> dict | None:
    if rep:
        nuevo = dict(cap)
        nuevo[nombre] = [*cap.get(nombre, []), valor]
        return nuevo
    if nombre in cap:
        return cap if cap[nombre].upper() == valor.upper() else None
    return {**cap, nombre: valor}


def forma(codigo: str | list[Token]) -> str:
    """Forma normalizada: bind → :B, cadena → 'S', número → N, identificador → ID salvo palabras clave y built-ins.

    No conserva nombres, mensajes ni literales: es lo que puede salir en resúmenes y en el catálogo.
    """
    toks = significativos(codigo) if isinstance(codigo, str) else codigo
    salida = []
    for t in toks:
        u = t.texto.upper()
        if t.tipo == "bind":
            salida.append(":B")
        elif t.tipo == "cadena":
            salida.append("'S'")
        elif t.tipo == "numero":
            salida.append("N")
        elif t.tipo in ("ident", "qident"):
            salida.append(u if t.tipo == "ident" and (u in PALABRAS_CLAVE or u in builtins()) else "ID")
        else:
            salida.append(t.texto)
    return " ".join(salida)
