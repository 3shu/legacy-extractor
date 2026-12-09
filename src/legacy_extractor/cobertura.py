"""Cobertura de la trazabilidad: todo elemento de un formulario o menú debe aparecer en TRAZABILIDAD.md.

Lo usan las skills de migración (APEX y, más adelante, React): cada elemento del modelo tiene una fila con su
destino o con "no migrado + razón". Ids en mayúsculas (Forms no distingue mayúsculas).
"""

from __future__ import annotations

import re
from collections import Counter

from .model import Formulario, Menu, Trigger


def _triggers(ts: list[Trigger]) -> list[str]:
    # El extractor llena `ejecucion` en casi todos los triggers: el sufijo @EJECUCION solo se agrega cuando dos
    # triggers comparten ámbito y nombre, para no colapsarlos en silencio.
    repetidos = Counter((t.ambito, t.nombre) for t in ts)
    return [f"trigger:{t.ambito}.{t.nombre}" + (f"@{t.ejecucion}" if repetidos[t.ambito, t.nombre] > 1 else "")
            for t in ts]


def elementos(artefacto: Formulario | Menu) -> list[str]:
    """Ids de los elementos del artefacto, en el orden del modelo, sin repetidos."""
    if isinstance(artefacto, Menu):
        ids = [f"item_menu:{s.nombre}.{i.nombre}" for s in artefacto.menus for i in s.items]
        ids += [f"unidad:{u.nombre}" for u in artefacto.unidades_programa]
    else:
        f = artefacto
        ids = [f"parametro:{p.nombre}" for p in f.parametros]
        ids += _triggers(f.triggers)
        for b in f.bloques:
            ids.append(f"bloque:{b.nombre}")
            ids += _triggers(b.triggers)
            for i in b.items:
                ids.append(f"item:{b.nombre}.{i.nombre}")
                ids += _triggers(i.triggers)
        ids += [f"unidad:{u.nombre}" for u in f.unidades_programa]
        ids += [f"relacion:{r.nombre}" for r in f.relaciones]
        ids += [f"lov:{x.nombre}" for x in f.lovs]
        ids += [f"grupo_registros:{g.nombre}" for g in f.grupos_registros]
        ids += [f"alerta:{a.nombre}" for a in f.alertas]
        ids += [f"timer:{t.nombre}" for t in f.timers]
        ids += [f"objeto_reporte:{o.nombre}" for o in f.objetos_reporte]
    return list(dict.fromkeys(i.upper() for i in ids))


_PRIMERA_CELDA = re.compile(r"^\s*\|\s*`([^`]+)`")


def ids_trazabilidad(md: str) -> set[str]:
    """Ids declarados: texto entre comillas invertidas al inicio de la primera celda de cada fila."""
    return {m.group(1).strip().upper() for linea in md.splitlines() if (m := _PRIMERA_CELDA.match(linea))}


def comparar(esperados: list[str], declarados: set[str]) -> tuple[list[str], list[str]]:
    """(faltantes en el orden de esperados, sobrantes ordenados)."""
    return [e for e in esperados if e not in declarados], sorted(declarados - set(esperados))
