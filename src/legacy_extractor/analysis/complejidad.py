"""Índice de complejidad de migración por artefacto (paso 8).

Fórmula y pesos en data/complejidad.yaml: puntos = Σ peso × medida. Índice relativo para
comparar y ordenar; no son horas de esfuerzo.
"""

from __future__ import annotations

from functools import cache
from importlib import resources

import yaml

from ..model import Artefacto, Formulario, Menu, ObjetoBD, Reporte
from .grafo import Grafo
from .riesgos import codigos


@cache
def config() -> dict:
    texto = resources.files("legacy_extractor").joinpath("data/complejidad.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(texto)


def medidas(a: Artefacto, g: Grafo) -> dict[str, int]:
    cods = [c for _, c in codigos(a, heredado=False)]  # el código heredado cuenta en su módulo padre
    hallazgos = [h for c in cods for h in c.hallazgos]
    m = {
        "lineas_codigo": sum(c.lineas for c in cods),
        "bloques_codigo": len(cods),
        "navegaciones": sum(t == "navega" for _, t, _ in g.salientes(a.id)),
        "hallazgos_alto": sum(h.riesgo == "alto" for h in hallazgos),
        "hallazgos_medio": sum(h.riesgo == "medio" for h in hallazgos),
        "riesgos_alto": sum(r.nivel == "alto" for r in a.riesgos),
        "riesgos_medio": sum(r.nivel == "medio" for r in a.riesgos),
    }
    if isinstance(a, Formulario):
        m |= {"bloques": len(a.bloques), "items": sum(len(b.items) for b in a.bloques),
              "relaciones": len(a.relaciones), "lovs": len(a.lovs)}
    elif isinstance(a, Reporte):
        def formato(nodos) -> int:
            return sum((n.trigger_formato is not None) + formato(n.hijos) for n in nodos)

        m |= {"consultas": len(a.consultas), "grupos": len(a.grupos),
              "columnas_calculadas": sum(c.tipo in ("formula", "resumen", "placeholder") for gr in a.grupos for c in gr.columnas),
              "triggers_formato": formato(a.layout)}
    elif isinstance(a, Menu):
        m["items_menu"] = sum(len(s.items) for s in a.menus)
    elif isinstance(a, ObjetoBD):
        m["columnas"] = len(a.columnas)
    return {k: v for k, v in m.items() if v}


def puntos(m: dict[str, int]) -> float:
    pesos = config()["pesos"]
    return round(sum(pesos.get(k, 0) * v for k, v in m.items()), 1)


def nivel(p: float) -> str:
    return [n for n, minimo in config()["niveles"].items() if p >= minimo][-1]
