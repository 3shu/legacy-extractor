"""Lo común a los emisores de `generar` (react, apex): planes, nombres, tareas para la IA, trazabilidad y conteo.

Cada emisor decide sus rutas; aquí no hay nada propio de un destino.
"""

from __future__ import annotations

import json
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Callable

from ..model import Formulario
from ..plsql.lexer import significativos
from .plan import _familia


class ErrorGenerar(Exception):
    pass


def seg(nombre: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")


def ident(nombre: str) -> str:
    return re.sub(r"\W", "_", nombre)


def md(s: str) -> str:
    return " ".join(str(s).split()).replace("|", "¦")


def efectivo(c: dict) -> dict:
    """Tipo de la columna de la BD si hay instantánea; si no, el del .fmb (SUPUESTO). Longitud: la menor de las dos
    (Forms no deja escribir más que el ítem y la BD no guarda más que la columna)."""
    if not c.get("bd"):
        return c
    fam = {"numero": "Number", "fecha": "Date", "texto": "Char"}.get(_familia(c["bd"]["tipo_dato"]) or "", c["tipo_dato"])
    largos = [x for x in (c["bd"]["longitud"], c["longitud"]) if x]
    return {**c, "tipo_dato": fam, "longitud": min(largos) if fam == "Char" and largos else None}


def cargar_planes(salida: Path, objetivo: str) -> tuple[str, list[dict]]:
    """Planes de <salida>/plan/ del módulo o formulario pedido; todos de un mismo módulo."""
    planes = []
    for ruta in sorted((salida / "plan").glob("*.json")):
        p = json.loads(ruta.read_text(encoding="utf-8"))
        if objetivo.upper() in (p["modulo"].upper(), p["formulario"].upper()):
            planes.append(p)
    if not planes:
        raise ErrorGenerar(f"Ningún plan de {salida / 'plan'} es del módulo o formulario {objetivo} (¿ejecutó `planificar`?)")
    modulos = {p["modulo"] for p in planes}
    if len(modulos) > 1:
        raise ErrorGenerar(f"{objetivo}: planes de varios módulos ({', '.join(sorted(modulos))})")
    return modulos.pop(), planes


def tablas(codigo: str) -> list[str]:
    toks = [t for t in significativos(codigo)]
    res, k = [], 0
    while k < len(toks):
        u = toks[k].texto.upper()
        if u in ("FROM", "JOIN", "UPDATE") or (u == "INTO" and k and toks[k - 1].texto.upper() == "INSERT"):
            k += 1
            while k < len(toks) and toks[k].tipo in ("ident", "qident"):
                nombre = toks[k].texto
                while k + 2 < len(toks) and toks[k + 1].texto == "." and toks[k + 2].tipo in ("ident", "qident"):
                    nombre += "." + toks[k + 2].texto
                    k += 2
                res.append(nombre.upper())
                k += 1
                if k < len(toks) and toks[k].tipo == "ident" and toks[k].texto.upper() not in ("WHERE", "SET", "ORDER", "GROUP", "VALUES"):
                    k += 1  # alias
                if k < len(toks) and toks[k].texto == ",":
                    k += 1
                    continue
                break
        else:
            k += 1
    return sorted(set(res) - {"DUAL"})


def elemento_modelo(f: Formulario, id_: str):
    from .plan import _triggers

    tipo, _, resto = id_.partition(":")
    if tipo == "UNIDAD":
        return next((u for u in f.unidades_programa if u.nombre.upper() == resto), None)
    if tipo == "TRIGGER":
        listas = [f.triggers] + [b.triggers for b in f.bloques] + [i.triggers for b in f.bloques for i in b.items]
        for ts in listas:
            for i, t in zip(_triggers(ts), ts):
                if i.upper() == id_:
                    return t
    return None


def copiar_paquetes(salida: Path, planes: list[dict], carpeta_sql: Path) -> list[str]:
    """Copia plan/paquetes/<LX_FORM>.pks|.pkb de los planes con paquete (paso 12e); se reescriben siempre.
    Devuelve las rutas relativas a la carpeta del destino (<MÓDULO>/sql/...)."""
    rutas = []
    for p in planes:
        if not p.get("paquete"):
            continue
        carpeta_sql.mkdir(parents=True, exist_ok=True)
        for ext in ("pkb", "pks"):
            shutil.copyfile(salida / "plan" / "paquetes" / f"{p['paquete']}.{ext}", carpeta_sql / f"{p['paquete']}.{ext}")
            rutas.append((carpeta_sql / f"{p['paquete']}.{ext}").relative_to(carpeta_sql.parent.parent).as_posix())
    return sorted(rutas)


def filas_manual(ruta: Path) -> dict[str, str]:
    """<MÓDULO>/TRAZABILIDAD_<FORM>.md (a mano, nunca se toca): id → fila, para lo ya resuelto por la IA o una persona."""
    if not ruta.is_file():
        return {}
    return {m.group(1).strip().upper(): linea.strip() for linea in ruta.read_text(encoding="utf-8").splitlines()
            if (m := re.match(r"\|\s*`([^`]+)`", linea.strip()))}


def avisos_manual(plan: dict, resueltas: dict, modulo: str) -> list[str]:
    """Filas a mano cuyo id no está en el plan (errata, elemento borrado): se ignoran, pero no en silencio."""
    return [f"{modulo}/TRAZABILIDAD_{plan['formulario']}.md: `{i}` no está en el plan; fila ignorada"
            for i in sorted(set(resueltas) - set(plan["elementos"]))]


def tareas(plan: dict, f: Formulario, por_padre: dict, resueltas: dict, destino: dict) -> list[dict]:
    """Un paquete por pendiente; el código heredado del mismo objeto padre va una sola vez en el módulo."""
    res = []
    for id_ in plan["pendientes_ia"]:
        if id_ in resueltas:
            continue
        e = plan["elementos"][id_]
        el = elemento_modelo(f, id_)
        tarea = {"id": id_, "formulario": plan["formulario"], "razon": e["razon"]}
        if "paquete" in e:
            tarea["paquete"] = e["paquete"]
        if el is not None and el.codigo is not None:
            h = getattr(el, "hereda_de", None)
            heredado = f"{h.modulo}.{h.objeto}" if h is not None and h.origen_codigo is not None else None
            if heredado and heredado in por_padre:
                por_padre[heredado]["tambien_en"].append(f"{plan['formulario']}#{id_}")
                continue
            tarea.update({
                "nombre": el.nombre,
                "ambito": getattr(el, "ambito", None),
                "heredado_de": heredado,
                "lineas": el.codigo.lineas,
                "codigo": el.codigo.texto,
                "items": sorted({hz.simbolo.upper().lstrip(":") for hz in el.codigo.hallazgos if hz.categoria == "referencia_item"}),
                "tablas": tablas(el.codigo.texto),
                "rutinas": sorted({hz.simbolo.upper() for hz in el.codigo.hallazgos if hz.categoria == "llamada"}),
                "builtins": sorted({hz.simbolo.upper() for hz in el.codigo.hallazgos
                                    if hz.categoria not in ("referencia_item", "llamada", "variable_global", "variable_system")}),
                "tambien_en": [],
            })
            if heredado:
                por_padre[heredado] = tarea
        tarea["destino"] = destino
        res.append(tarea)
    return res


def trazabilidad(plan: dict, modulo: str, destino: str, destino_nombre: str, resueltas: dict,
                 ruta_generado: Callable[[str], str], ruta_manual: str, nota_rutas: str) -> str:
    filas = [
        f"# Trazabilidad Forms → {destino_nombre} — módulo {modulo}, formulario {plan['formulario']}",
        "",
        f"Prellenada por `legacy-extractor generar --destino {destino}` (se reescribe en cada ejecución; lo resuelto a mano va",
        f"en `{modulo}/TRAZABILIDAD_{plan['formulario']}.md` y reemplaza aquí su fila). {nota_rutas} Estado: `generado (<patrón>)`,",
        "`pendiente-ia` (tarea en `TAREAS_IA.json`) o `pendiente-humano`. Sombra: pendiente hasta tener la BD del cliente.",
        "",
        "| Id | Elemento | Destino | Sombra | Estado |",
        "|---|---|---|---|---|",
    ]
    for id_, e in plan["elementos"].items():
        tipo = id_.split(":")[0]
        if e["via"] != "generado" and id_ in resueltas:
            filas.append(resueltas[id_])
            continue
        if e["via"] == "generado":
            destino_fila = f"{e['destino']} (`{ruta_generado(id_)}`)"
            estado = f"generado ({e.get('patron') or 'estructura'})"
        elif e["via"] == "pendiente_ia":
            destino_fila, estado = f"`{ruta_manual}` (TAREAS_IA.json): {e['razon']}", "pendiente-ia"
        else:
            destino_fila, estado = e["razon"], "pendiente-humano"
        filas.append(f"| `{id_}` | {tipo.lower()} | {md(destino_fila)} | pendiente (sin BD del cliente) | {md(estado)} |")
    return "\n".join(filas) + "\n"


def conteo(plan: dict, resueltas: dict) -> dict:
    """`elementos` y `pct_generado` del manifiesto. Una fila a mano pendiente-humano no cuenta como resuelta."""
    cuenta = Counter(("pendiente_humano" if "| pendiente-humano" in resueltas[i] else "resuelto_manual")
                     if e["via"] != "generado" and i in resueltas else e["via"] for i, e in plan["elementos"].items())
    total = sum(cuenta.values())
    return {
        "elementos": {"total": total, **{k: cuenta.get(k, 0) for k in ("generado", "pendiente_ia", "pendiente_humano", "resuelto_manual")}},
        "pct_generado": round(100 * cuenta.get("generado", 0) / total, 1) if total else 0.0,
    }
