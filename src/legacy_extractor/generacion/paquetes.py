"""Extracción determinista de triggers y unidades a un paquete de BD `LX_<FORM>` (paso 12e).

Módulo puro (sin red): selecciona lo que solo trabaja con datos, calcula la firma, traduce el
patrón de error de Forms (MESSAGE + RAISE FORM_TRIGGER_FAILURE) y arma el texto `.pks/.pkb`.
Diseño en `docs/superpowers/specs/2026-12-11-extraccion-paquetes-design.md`.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from legacy_extractor.model import ADAPTADOR_DOCUMENTO, Formulario, ObjetoBD
from legacy_extractor.plsql.analyzer import buscar_builtin
from legacy_extractor.plsql.lexer import Token, significativos, tokenizar

MAX_IDENT = 30
_RAISE_APP = "RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje)"
_ABREN = {"BEGIN", "IF", "LOOP", "CASE"}
_CORTAN = {"ELSE", "ELSIF", "WHEN", "EXCEPTION"}
# Saltos que pueden evitar el RAISE en cualquier nivel: el MESSAGE se mostraría y el trigger acabaría bien.
_SALTAN = {"RETURN", "GOTO", "EXIT"}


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
        if p in _SALTAN:
            return False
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


# --------------------------------------------------------------------------- selección, firma y texto

_CONSULTAS = {"SELECT", "INSERT", "UPDATE", "DELETE", "MERGE", "SECUENCIA"}
# RAISE_APPLICATION_ERROR es PL/SQL puro (el catálogo lo lista como control_errores).
_CONTROL = {"RAISE", "WHEN OTHERS", "RAISE_APPLICATION_ERROR"}
_TIPOS_BD = ("paquete", "funcion", "procedimiento", "secuencia")
# Funciones de la BD que el catálogo lista por su riesgo en la migración (igual que sombra/lx_sombra._DE_LA_BD).
_DE_LA_BD = {"USER", "UID", "SYS_CONTEXT", "RAISE_APPLICATION_ERROR"}


@dataclass
class Extraccion:
    paquete: str  # LX_<FORM> ya acortado
    pks: str | None  # None si no se extrae nada
    pkb: str | None
    elementos: dict[str, dict] = field(default_factory=dict)  # id → {"paquete": {...}} o {"paquete_descartado": regla}
    avisos: list[str] = field(default_factory=list)


def cargar_bd(salida: Path) -> dict[str, str]:
    """Instantánea de BD del modelo: nombre (mayúsculas) → código de paquete (especificación), función,
    procedimiento o secuencia (`""` si no tiene código)."""
    bd: dict[str, str] = {}
    for ruta in sorted((salida / "modelo" / "objeto_bd").glob("*.json")):
        o = ADAPTADOR_DOCUMENTO.validate_json(ruta.read_text(encoding="utf-8")).artefacto
        if isinstance(o, ObjetoBD) and o.tipo_objeto in _TIPOS_BD:
            bd.setdefault(o.nombre.upper(), o.codigo.texto if o.codigo else "")
    return bd


def _resuelta(simbolo: str, bd: dict[str, str], unidades: set[str]) -> bool:
    return simbolo in bd or simbolo.split(".")[0] in bd or simbolo in unidades


def _regla(el, es_unidad: bool, bd: dict[str, str], unidades: set[str]) -> str | None:
    """Primera regla de descarte (diseño §3.1) que cumple el elemento, o None si se puede extraer."""
    if es_unidad and el.tipo not in ("procedimiento", "funcion"):
        return f"unidad:{el.tipo}"
    hs = el.codigo.hallazgos
    for h in hs:
        s = h.simbolo.upper()
        if h.categoria == "consulta" and s not in _CONSULTAS:
            return f"consulta:{s}"
        if h.categoria == "control_errores" and s not in _CONTROL:
            return f"control_errores:{s}"
        if h.categoria == "mensaje" and s != "MESSAGE":
            return f"mensaje:{s}"
        if h.categoria not in ("consulta", "control_errores", "mensaje", "referencia_item", "llamada"):
            return f"categoria:{h.categoria}"
    if es_unidad and any(h.categoria == "referencia_item" for h in hs):
        return "unidad_con_items"
    for h in hs:
        if h.categoria == "llamada" and not _resuelta(h.simbolo.upper(), bd, unidades):
            return f"llamada:{h.simbolo.upper()}"
    if not any(h.categoria == "consulta" for h in hs) and not any(
            h.categoria == "llamada" and _resuelta(h.simbolo.upper(), bd, set()) for h in hs):
        return "sin_sql"
    if traducir_errores(el.codigo.texto) is None:
        return "mensaje_sin_raise"
    return None


def _builtin(codigo: str) -> str | None:
    """Red de seguridad (como sombra/lx_sombra.bind_items): un built-in de Forms que quedó en el código."""
    toks = significativos(codigo)
    for i, t in enumerate(toks):
        if t.tipo != "ident" or (i and toks[i - 1].texto == "."):
            continue
        n = t.texto.upper()
        if n in _DE_LA_BD or n.startswith("DBMS_"):
            continue
        if i + 2 < len(toks) and toks[i + 1].texto == "." and toks[i + 2].tipo == "ident":
            if buscar_builtin(f"{n}.{toks[i + 2].texto.upper()}"):
                return f"{n}.{toks[i + 2].texto.upper()}"
        if n == "FORM_TRIGGER_FAILURE" or buscar_builtin(n):
            return n
    return None


def _parametros(el, f: Formulario, plan: dict) -> list[dict]:
    """Un parámetro por :BLOQUE.ITEM en orden de aparición; modo por la unión de accesos (diseño §3.2)."""
    accesos: dict[str, set] = {}
    for h in el.codigo.hallazgos:
        if h.categoria == "referencia_item":
            accesos.setdefault(h.simbolo.upper().lstrip(":"), set()).add(h.acceso)
    items = {f"{b.nombre}.{i.nombre}".upper(): i for b in f.bloques for i in b.items}
    campos = {c["item"]: (p["tabla"], c["columna"]) for p in plan.get("pantallas", []) for c in p["campos"]}
    cortos = [r.split(".")[-1] for r in accesos]
    res = []
    for ref, acc in accesos.items():
        bloque, _, item = ref.rpartition(".")
        nombre = f"p_{item}" if cortos.count(item) == 1 else f"p_{bloque}_{item}"
        # Toda escritura es IN OUT: con OUT, una escritura que no ocurre (condicional) dejaría el ítem en NULL,
        # y Forms lo conserva (revisión final 12e; desvía de la spec §3.2, que pedía OUT si solo se escribe).
        modo = "IN" if acc == {"lectura"} else "IN OUT"
        it = items.get(ref)
        tabla, columna = campos.get(ref, (None, None))
        res.append({"nombre": nombre_corto(nombre).lower(), "item": ref, "modo": modo,
                    "tipo": tipo_plsql(it.tipo_dato if it else None), "tabla": tabla, "columna": columna,
                    **({} if it and it.tipo_dato else {"tipo_desconocido": True})})
    return res


def _cambiar_binds(codigo: str, nombres: dict[str, str]) -> str:
    return "".join(nombres[t.texto[1:].upper()] if t.tipo == "bind" and t.texto[1:].upper() in nombres else t.texto
                   for t in tokenizar(codigo))


def partir_declare(codigo: str) -> tuple[str | None, str]:
    """(declaraciones, bloque desde su BEGIN principal) si el código empieza por DECLARE; si no, (None, código).

    El BEGIN principal es el último que abre un bloque en el nivel superior (las rutinas anidadas en las
    declaraciones abren y cierran los suyos antes)."""
    toks = tokenizar(codigo)
    sig = [k for k, t in enumerate(toks) if t.tipo not in ("espacio", "comentario")]
    if not sig or _palabra(toks[sig[0]]) != "DECLARE":
        return None, codigo
    nivel, principal = 0, None
    for n, k in enumerate(sig[1:], 1):
        p = _palabra(toks[k])
        tras_end = _palabra(toks[sig[n - 1]]) == "END"
        if p == "END":
            nivel -= 1
        elif p in _ABREN and not tras_end:
            if nivel == 0 and p == "BEGIN":
                principal = k
            nivel += 1
    if principal is None:
        return None, codigo
    texto = lambda a, b: "".join(t.texto for t in toks[a:b])
    return texto(sig[0] + 1, principal).strip("\n"), texto(principal, len(toks))


def _procedimiento(id_: str, nombre: str, params: list[dict], codigo: str, usa_mensaje: bool) -> tuple[str, str]:
    """(cabecera para la especificación, texto del procedimiento para el cuerpo)."""
    firma = ", ".join(f"{p['nombre']} {p['modo']} {p['tipo']}" for p in params)
    cabecera = f"PROCEDURE {nombre}" + (f"({firma})" if firma else "")
    notas = [p["item"] for p in params if p.get("tipo_desconocido")]
    origen = f"-- Origen: {id_}" + (f" (tipo desconocido, VARCHAR2: {', '.join(notas)})" if notas else "")
    declaraciones, bloque = partir_declare(codigo)
    if declaraciones is None:
        bloque = f"BEGIN\n{codigo.rstrip()}\nEND;"
    decl = (["  v_lx_mensaje VARCHAR2(4000);"] if usa_mensaje else []) + ([declaraciones] if declaraciones else [])
    return cabecera, "\n".join([origen, cabecera + " IS", *decl, bloque.rstrip()])


def texto_unidad(id_: str, texto: str, usa_mensaje: bool) -> str:
    """La unidad tal cual; si usa el mensaje, su variable va tras el primer IS/AS de nivel superior."""
    if usa_mensaje:
        toks, nivel = tokenizar(texto), 0
        for k, t in enumerate(toks):
            nivel += t.texto == "("
            nivel -= t.texto == ")"
            if nivel == 0 and _palabra(t) in ("IS", "AS"):
                texto = "".join(x.texto for x in toks[: k + 1]) + "\n  v_lx_mensaje VARCHAR2(4000);" + \
                    "".join(x.texto for x in toks[k + 1:])
                break
    return f"-- Origen: {id_}\n{texto.strip()}"


def _normal(texto: str) -> str:
    t = re.sub(r"\s+", "", texto.upper())
    return t.removeprefix("CREATEORREPLACE").rstrip("/")


def extraer(f: Formulario, plan: dict, bd: dict[str, str]) -> Extraccion:
    """Triggers y unidades `pendiente_ia` que solo trabajan con datos → paquete `LX_<FORM>` (diseño §3)."""
    from .comun import elemento_modelo

    paquete = nombre_corto("LX_" + f.nombre)
    x = Extraccion(paquete, None, None)
    cand = {}
    for id_, e in plan["elementos"].items():
        if id_.split(":")[0] in ("TRIGGER", "UNIDAD") and e["via"] == "pendiente_ia":
            el = elemento_modelo(f, id_)
            if el is not None and el.codigo is not None:
                cand[id_] = el
    # Unidades primero, hasta punto fijo: una unidad que llama a otra descartada también se descarta.
    unidades = {el.nombre.upper() for i, el in cand.items() if i.startswith("UNIDAD:")}
    while True:
        fuera = {el.nombre.upper() for i, el in cand.items()
                 if i.startswith("UNIDAD:") and el.nombre.upper() in unidades and _regla(el, True, bd, unidades)}
        if not fuera:
            break
        unidades -= fuera
    cabeceras, cuerpos_u, cuerpos_t = [], [], []
    for id_, el in cand.items():
        es_unidad = id_.startswith("UNIDAD:")
        regla = _regla(el, es_unidad, bd, unidades)
        traducido, usa = traducir_errores(el.codigo.texto) if regla is None else (None, False)
        if regla is None and (b := _builtin(traducido)):
            regla = f"builtin:{b}"
        if regla is not None:
            x.elementos[id_] = {"paquete_descartado": regla}
            continue
        secuencia = any(h.simbolo.upper() == "SECUENCIA" for h in el.codigo.hallazgos)
        if es_unidad:
            cuerpos_u.append(texto_unidad(id_, traducido, usa))
            x.elementos[id_] = {"paquete": {"nombre": paquete, "procedimiento": el.nombre.upper(), "parametros": [],
                                            "error": -20000, "secuencia": secuencia, "privada": True}}
            continue
        nombre = nombre_corto("_".join(p for p in re.split(r"[.\-@]+", id_.partition(":")[2]) if p))
        params = _parametros(el, f, plan)
        codigo = _cambiar_binds(traducido, {p["item"]: p["nombre"] for p in params})
        cabecera, texto = _procedimiento(id_, nombre, params, codigo, usa)
        cabeceras.append(f"  -- Origen: {id_}\n  {cabecera};")
        cuerpos_t.append(texto)
        x.elementos[id_] = {"paquete": {"nombre": paquete, "procedimiento": nombre,
                                        "parametros": [{k: v for k, v in p.items() if k != "tipo_desconocido"} for p in params],
                                        "error": -20000, "secuencia": secuencia}}
    if not cabeceras:
        return x
    # ponytail: las unidades van en el orden del modelo, sin declaraciones adelantadas; si una llama a otra
    # que va después, el cuerpo no compila (lo detecta lx_paquetes.py). Añadirlas si aparece en La Regional.
    x.pks = f"CREATE OR REPLACE PACKAGE {paquete} AS\n" + "\n".join(cabeceras) + f"\nEND {paquete};\n/\n"
    x.pkb = f"CREATE OR REPLACE PACKAGE BODY {paquete} AS\n\n" + "\n\n".join(cuerpos_u + cuerpos_t) + \
        f"\n\nEND {paquete};\n/\n"
    if paquete in bd and _normal(bd[paquete]) != _normal(x.pks):
        x.avisos.append(f"{paquete} ya existe en la BD con otro contenido: no se genera")
        x.pks = x.pkb = None
        x.elementos = {i: v for i, v in x.elementos.items() if "paquete" not in v}
    return x
