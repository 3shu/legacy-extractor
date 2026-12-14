"""Estimación de esfuerzo por artefacto y por módulo (paso 10).

Tabla de horas en data/estimacion.yaml (factor asistida calibrado con un módulo; ver el archivo). Determinista:
mismo modelo y misma tabla -> mismas cifras. Neutral respecto de la tecnología destino.
"""

from __future__ import annotations

from functools import cache
from importlib import resources

import yaml

TERNA = ("minimo", "probable", "maximo")


@cache
def config() -> dict:
    texto = resources.files("legacy_extractor").joinpath("data/estimacion.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(texto)


def _terna(valor, nivel: str) -> list[float]:
    return valor if isinstance(valor, list) else valor[nivel]


def _pert(t: list[float]) -> float:
    return (t[0] + 4 * t[1] + t[2]) / 6


def _dict(t: list[float]) -> dict:
    return {**{k: round(float(v), 1) for k, v in zip(TERNA, t)}, "esperado": round(_pert(t), 1)}


def artefacto(tipo: str, nivel: str, niveles_riesgo: list[str], modo: str = "asistida") -> dict:
    """Horas de construcción de un artefacto (`modo` asistida o tradicional). `tipo` = clave de `construccion`."""
    cfg = config()
    f = cfg["factor_asistida"] if modo == "asistida" else 1
    base = [f * h for h in _terna(cfg["construccion"].get(tipo, cfg["construccion"]["otro"]), nivel)]
    extra = [f * sum(cfg["por_riesgo"][n][k] for n in niveles_riesgo) for k in range(3)]
    return {"base": _dict(base), "riesgos": _dict(extra), **_dict([b + e for b, e in zip(base, extra)])}


def total(horas_artefactos: list[dict]) -> dict:
    """Construcción + transversales + contingencia a partir de las horas de cada artefacto."""
    cfg = config()
    constr = [sum(h[k] for h in horas_artefactos) for k in TERNA]
    trans = {n: [c * p / 100 for c in constr] for n, p in cfg["transversales"].items()}
    subtotal = [c + sum(t[k] for t in trans.values()) for k, c in enumerate(constr)]
    cont = [s * cfg["contingencia"] / 100 for s in subtotal]
    tot = [s + c for s, c in zip(subtotal, cont)]
    dias = cfg["horas_por_dia"]
    return {
        "construccion": _dict(constr),
        "transversales": {n: {"porcentaje": cfg["transversales"][n], **_dict(t)} for n, t in trans.items()},
        "contingencia": {"porcentaje": cfg["contingencia"], **_dict(cont)},
        "total_horas": _dict(tot),
        "total_dias_persona": _dict([t / dias for t in tot]),
        "horas_por_dia": dias,
    }
