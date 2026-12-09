"""Módulos funcionales: por configuración (config/modulos.yaml) o propuesta automática (paso 8).

1. Semillas:
   - Con configuración: cada artefacto va al primer módulo (en el orden del archivo) con un
     patrón fnmatch que coincida con su id (`formulario:EMI*`) o su nombre (`EMI*`).
   - Sin configuración: componentes conexos de formularios y reportes unidos por navegación
     y ejecución de reportes. Los menús y los formularios concentradores (navegan a
     `concentrador_min_destinos` formularios o más, data/complejidad.yaml) van a NAVEGACION
     y no unen módulos. Cada componente se llama MOD_<primer nombre en orden alfabético>.
2. Propagación: un artefacto sin módulo (librería, objeto de BD...) toma el módulo de quienes
   lo usan si todos son del mismo módulo; se repite hasta que nada cambie. Después, lo usado
   por varios módulos (o solo por lo compartido) -> COMPARTIDO. Los cuerpos de paquete siguen a
   su especificación y los triggers de BD a su tabla (aristas del grafo).
3. Resto: sin usos detectados -> SIN_REFERENCIAS (formularios, reportes y menús que no
   coinciden con la configuración -> SIN_ASIGNAR).

ponytail: heurística de dos pasadas (primero un solo módulo, después varios -> COMPARTIDO); un objeto
usado por un módulo y por algo que solo se resuelve en la segunda pasada queda en ese módulo.
Ajustar con config/modulos.yaml si hace falta.
"""

from __future__ import annotations

from fnmatch import fnmatchcase
from pathlib import Path

import yaml

from ..model import Artefacto
from .complejidad import config as config_complejidad
from .grafo import Grafo

NAVEGACION, COMPARTIDO, SIN_REFERENCIAS, SIN_ASIGNAR = "NAVEGACION", "COMPARTIDO", "SIN_REFERENCIAS", "SIN_ASIGNAR"
DESCRIPCIONES = {
    NAVEGACION: "Menús y formularios concentradores (navegan a muchos formularios)",
    COMPARTIDO: "Usado por varios módulos: migrar como base común antes que los módulos",
    SIN_REFERENCIAS: "Sin usos detectados desde formularios, menús, reportes o librerías: confirmar si sigue vigente",
    SIN_ASIGNAR: "No coincide con ningún patrón de la configuración de módulos",
}


def cargar_config(ruta: Path) -> dict[str, dict]:
    """{módulo: {descripcion, artefactos: [patrones], submodulos: {nombre: {descripcion, artefactos}}}} validado de forma mínima."""
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    modulos = datos.get("modulos")
    if not isinstance(modulos, dict) or not modulos:
        raise ValueError(f"{ruta}: se esperaba una clave 'modulos' con al menos un módulo")
    for nombre, m in modulos.items():
        if not isinstance(m, dict):
            raise ValueError(f"{ruta}: el módulo {nombre!r} debe ser un diccionario")
        subs = m.setdefault("submodulos", {}) or {}
        m["submodulos"] = subs
        if not isinstance(subs, dict) or any(not isinstance(s, dict) or not isinstance(s.get("artefactos"), list) for s in subs.values()):
            raise ValueError(f"{ruta}: cada submódulo de {nombre!r} necesita una lista 'artefactos' de patrones")
        if not isinstance(m.setdefault("artefactos", []), list) or not (m["artefactos"] or subs):
            raise ValueError(f"{ruta}: el módulo {nombre!r} necesita una lista 'artefactos' de patrones o 'submodulos'")
    return {str(k): v for k, v in modulos.items()}


def _coincide(a: Artefacto, patrones: list[str]) -> bool:
    return any(fnmatchcase(a.id.upper(), p.upper()) or fnmatchcase(a.nombre.upper(), p.upper()) for p in patrones)


def _semillas_config(artefactos: list[Artefacto], cfg: dict[str, dict]) -> dict[str, str]:
    asignacion = {}
    for a in artefactos:
        for nombre, m in cfg.items():
            if _coincide(a, m["artefactos"]) or any(_coincide(a, s["artefactos"]) for s in m["submodulos"].values()):
                asignacion[a.id] = nombre
                break
    return asignacion


def _semillas_auto(artefactos: list[Artefacto], g: Grafo) -> dict[str, str]:
    minimo = config_complejidad()["concentrador_min_destinos"]
    unidades = {a.id for a in artefactos if a.tipo in ("formulario", "reporte")}
    asignacion = {a.id: NAVEGACION for a in artefactos if a.tipo == "menu"}
    for i in sorted(unidades):
        if len({d for d, t, _ in g.salientes(i) if t == "navega"}) >= minimo:
            asignacion[i] = NAVEGACION
    unidades -= set(asignacion)
    padre = {i: i for i in unidades}

    def raiz(i: str) -> str:
        while padre[i] != i:
            i = padre[i]
        return i

    for (o, d, t) in sorted(g.aristas):
        if t in ("navega", "ejecuta_reporte") and o in unidades and d in unidades:
            padre[max(raiz(o), raiz(d))] = min(raiz(o), raiz(d))
    nombres = {a.id: a.nombre for a in artefactos}
    componentes: dict[str, list[str]] = {}
    for i in sorted(unidades):
        componentes.setdefault(raiz(i), []).append(i)
    for miembros in componentes.values():
        nombre = "MOD_" + min(nombres[i].upper() for i in miembros)
        asignacion |= dict.fromkeys(miembros, nombre)
    return asignacion


def asignar(artefactos: list[Artefacto], g: Grafo, cfg: dict[str, dict] | None) -> dict[str, str]:
    """id de artefacto -> módulo."""
    asignacion = _semillas_config(artefactos, cfg) if cfg else _semillas_auto(artefactos, g)
    if cfg:  # formularios, reportes y menús solo se asignan por patrón, nunca por propagación
        asignacion |= {a.id: SIN_ASIGNAR for a in artefactos if a.id not in asignacion and a.tipo in ("formulario", "reporte", "menu")}
    pendientes = sorted(a.id for a in artefactos if a.id not in asignacion)
    usado_por: dict[str, set[str]] = {}
    for (o, d, _) in g.aristas:
        usado_por.setdefault(d, set()).add(o)

    def propagar(compartir: bool) -> None:
        cambio = True
        while cambio:
            cambio = False
            for i in pendientes:
                if i in asignacion:
                    continue
                usos = {asignacion[o] for o in usado_por.get(i, ()) if o in asignacion and asignacion[o] != SIN_REFERENCIAS}
                if len(usos) > 1:
                    usos.discard(NAVEGACION)  # lo que usa un menú y un módulo es del módulo
                if len(usos) == 1 or (compartir and usos):
                    asignacion[i] = usos.pop() if len(usos) == 1 else COMPARTIDO
                    cambio = True

    propagar(False)  # primero lo que usa un solo módulo
    propagar(True)   # luego lo que usan varios (y lo que solo usa lo compartido)
    for i in pendientes:
        asignacion.setdefault(i, SIN_REFERENCIAS)
    return asignacion


def descripciones(asignacion: dict[str, str], cfg: dict[str, dict] | None) -> dict[str, str]:
    auto = "Propuesta automática: formularios y reportes conectados por navegación, con lo que solo ellos usan"
    base = {m: auto for m in asignacion.values() if m.startswith("MOD_")} if not cfg else {}
    return base | DESCRIPCIONES | {k: str(v.get("descripcion") or "") for k, v in (cfg or {}).items()}


def submodulos(artefactos: list[Artefacto], g: Grafo, cfg: dict[str, dict] | None, asignacion: dict[str, str]) -> dict[str, str]:
    """id -> submódulo (solo módulos de la configuración con 'submodulos').

    Semilla: el primer submódulo de su módulo cuyo patrón coincide. El resto del módulo toma el
    submódulo de quienes lo usan dentro del mismo módulo (los que ya tienen uno) si es uno solo;
    si no, queda sin submódulo (parte común del módulo).
    ponytail: misma heurística de una pasada que asignar(); fijar con patrones si hace falta.
    """
    if not cfg:
        return {}
    sub = {}
    for a in artefactos:
        subs = cfg.get(asignacion[a.id], {}).get("submodulos", {})
        primero = next((s for s, d in subs.items() if _coincide(a, d["artefactos"])), None)
        if primero:
            sub[a.id] = primero
    usado_por: dict[str, set[str]] = {}
    for (o, d, _) in g.aristas:
        usado_por.setdefault(d, set()).add(o)
    pendientes = sorted(i for i in asignacion if i not in sub and cfg.get(asignacion[i], {}).get("submodulos"))
    cambio = True
    while cambio:
        cambio = False
        for i in pendientes:
            if i in sub:
                continue
            usos = {sub[o] for o in usado_por.get(i, ()) if o in sub and asignacion.get(o) == asignacion[i]}
            if len(usos) == 1:
                sub[i] = usos.pop()
                cambio = True
    return sub
