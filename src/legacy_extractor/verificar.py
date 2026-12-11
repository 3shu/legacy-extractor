"""Fase verificar (paso 12d): comprobación estructural, determinista y sin red de un módulo generado + resuelto a mano.

Diseño: docs/superpowers/specs/2026-12-10-verificar-aprender-design.md §5. Escribe <destino-dir>/<MÓDULO>/
VERIFICACION.md y .json. Un archivo esperado que falta es una diferencia: nunca "0 diferencias" sin comparar.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from .cobertura import comparar, elementos
from .model import ADAPTADOR_DOCUMENTO, Formulario, Menu

FORMATO = "1"
SQLCL = os.environ.get("LX_SQLCL", "/Users/3shumac/Documents/apps/oracle/sqlcl/bin/sql")
_ID = re.compile(r"^\s*\|\s*`([^`]+)`")
_ORIGEN = re.compile(r"Origen:(.*)")
_ID_ORIGEN = re.compile(r"[A-Z_]+:[^\s,()`*/]+", re.I)  # el id de la trazabilidad (TRIGGER:…), sin distinguir mayúsculas
_SPAN = re.compile(r"`([^`\s]+)`")
_SOMBRA = re.compile(r"diferencias: (\d+)")


class ErrorVerificar(Exception):
    """Falta el manifiesto o el modelo: no se puede verificar (código 2)."""


def filas(md: str) -> dict[str, tuple[str, str]]:
    """id (mayúsculas) → (celda Destino = 3.ª, celda Estado = última) de cada fila de una trazabilidad."""
    r = {}
    for linea in md.splitlines():
        if m := _ID.match(linea):
            celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
            r[m.group(1).strip().upper()] = (celdas[2] if len(celdas) > 2 else "", celdas[-1])
    return r


def _estado(celda: str) -> str:
    for e in ("no migrado", "migrado", "generado", "pendiente-ia", "pendiente-humano"):
        if celda.lower().startswith(e):
            return e
    return celda


def _leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8") if ruta.is_file() else ""


def _ids_origen(archivos: list[Path]) -> set[str]:
    ids = set()
    for a in archivos:
        for m in _ORIGEN.finditer(_leer(a)):
            ids.update(i.rstrip(".:;").upper() for i in _ID_ORIGEN.findall(m.group(1)))
    return ids


def _manuales(f: dict, destino: str, d: Path) -> list[Path]:
    if destino == "apex":
        return [d / f["paquete_manual"]] if f.get("paquete_manual") else []
    app = d / "aplicacion"
    carpetas = [app / "api/src" / f["mod"] / "manual" / f["dir"], app / "web/src/features" / f["mod"] / "manual" / f["dir"]]
    return [p for c in carpetas if c.is_dir() for p in sorted(c.rglob("*")) if p.is_file()]


def _formulario(salida: Path, modulo: str, f: dict, destino: str, d: Path, tareas: set[str]) -> dict:
    nombre = f["formulario"]
    ruta_modelo = salida / "modelo" / "formulario" / f"{nombre}.json"
    if not ruta_modelo.is_file():
        raise ErrorVerificar(f"No existe el modelo {ruta_modelo}")
    artefacto = ADAPTADOR_DOCUMENTO.validate_json(ruta_modelo.read_text(encoding="utf-8")).artefacto
    assert isinstance(artefacto, (Formulario, Menu))
    mod = d / modulo
    comp: dict[str, int] = {}
    dif: list[str] = []

    def anotar(clave: str, lista: list[str]) -> None:
        comp[clave] = len(lista)
        dif.extend(lista)

    ruta_completa = mod / "generado" / f"TRAZABILIDAD_{nombre}.md"
    completa = filas(_leer(ruta_completa))
    if not ruta_completa.is_file():
        anotar("cobertura", [f"no existe {ruta_completa.relative_to(d)}"])
    else:
        faltan, sobran = comparar(elementos(artefacto), set(completa))
        anotar("cobertura", [f"falta en la trazabilidad: {i}" for i in faltan] + [f"sobra en la trazabilidad: {i}" for i in sobran])
    estados = {i: _estado(e) for i, (_, e) in completa.items()}
    pendientes = [i for i, e in estados.items() if e == "pendiente-ia"]
    anotar("tareas", [f"pendiente-ia{' (tarea en TAREAS_IA.json)' if i in tareas else ''}: {i}" for i in pendientes]
           + [f"tarea abierta en TAREAS_IA.json: {i}" for i in sorted(tareas - set(pendientes))])
    humanos = [i for i, e in estados.items() if e == "pendiente-humano"]
    anotar("pendiente_humano", [f"pendiente-humano: {i}" for i in humanos])
    archivos = [d / "aplicacion" / a for a in f.get("archivos", [])]
    if destino == "apex" and f.get("paquete_manual"):
        archivos.append(d / f["paquete_manual"])
    anotar("archivos", [f"no existe el archivo del manifiesto: {a.relative_to(d / 'aplicacion') if a.is_relative_to(d / 'aplicacion') else a.relative_to(d)}"
                        for a in archivos if not a.is_file()])

    ruta_mano = mod / f"TRAZABILIDAD_{nombre}.md"
    mano = filas(_leer(ruta_mano if ruta_mano.is_file() else mod / "TRAZABILIDAD.md"))
    origen = _ids_origen(_manuales(f, destino, d))
    sin_origen, rutas, sin_razon = [], [], []
    for i, (dest, est) in mano.items():
        e = _estado(est)
        if e == "migrado":
            if "manual" in dest and i not in origen:
                sin_origen.append(f"sin `Origen: {i}` en el código manual: {i}")
            for r in _SPAN.findall(dest):
                if "/" in r and "..." not in r and not any((b / r).exists() for b in (d / "aplicacion", d, mod)):
                    rutas.append(f"ruta citada inexistente: {r} ({i})")
        elif e == "no migrado" and not dest and est.lower().strip() == "no migrado":
            sin_razon.append(f"no migrado sin razón: {i}")
    anotar("origen", sin_origen)
    anotar("rutas_citadas", rutas)
    anotar("no_migrado_con_razon", sin_razon)

    sombras = sorted(mod.rglob(f"RESULTADOS_SOMBRA_{nombre}.md")) if mod.is_dir() else []
    if not sombras:
        sombra = "sin sombra"
    else:
        m = _SOMBRA.search(_leer(sombras[0]))
        n = int(m.group(1)) if m else None
        sombra = f"{n} diferencias" if m else "ilegible"
        anotar("sombra", [] if n == 0 else [f"sombra: {sombra} ({sombras[0].relative_to(d)})"])
    return {"comprobaciones": comp, "diferencias": dif, "pendientes_humano": humanos, "sombra": sombra}


def _ejecutar(args: list[str], cwd: Path, entrada: str | None = None) -> tuple[bool, str]:
    try:
        r = subprocess.run(args, cwd=cwd, input=entrada, text=True, capture_output=True, timeout=900)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    return r.returncode == 0, r.stdout + r.stderr


def _herramientas(destino: str, d: Path, build: bool) -> tuple[dict[str, str], list[str]]:
    if destino == "apex":
        if not Path(SQLCL).is_file():
            return {"apex validate": f"omitido (SQLcl no está en {SQLCL}; defina LX_SQLCL)"}, []
        ok, texto = _ejecutar([SQLCL, "-S", "/nolog"], d, "apex validate -input aplicacion\nexit\n")
        ok = ok and "Validation successful" in texto
        return {"apex validate": "ok" if ok else "falla"}, [] if ok else [f"apex validate falla: {texto.strip()[-500:]}"]
    if not build:
        return {"npm run build": "omitido (use --build)"}, []
    res, dif = {}, []
    for parte in ("api", "web"):
        ok, texto = _ejecutar(["npm", "run", "build"], d / "aplicacion" / parte)
        res[f"npm run build ({parte})"] = "ok" if ok else "falla"
        if not ok:
            dif.append(f"npm run build ({parte}) falla: {texto.strip()[-500:]}")
    return res, dif


def verificar(salida: Path, modulo: str, destino: str, destino_dir: Path, build: bool = False) -> dict:
    d = destino_dir
    ruta = d / modulo / "generado" / "manifiesto_generado.json"
    if not ruta.is_file():
        raise ErrorVerificar(f"No existe {ruta}: ejecute antes `generar {modulo} --destino {destino}`")
    manifiesto = json.loads(ruta.read_text(encoding="utf-8"))
    tareas_json = d / modulo / "generado" / "TAREAS_IA.json"
    tareas = json.loads(tareas_json.read_text(encoding="utf-8"))["tareas"] if tareas_json.is_file() else []
    formularios = {}
    for f in manifiesto["formularios"]:
        abiertas = {t["id"].upper() for t in tareas if t.get("formulario") == f["formulario"]}
        formularios[f["formulario"]] = _formulario(salida, modulo, f, destino, d, abiertas)
    herramientas, dif_mod = _herramientas(destino, d, build)
    r = {
        "formato_verificacion": FORMATO, "modulo": modulo, "destino": destino, "formularios": formularios,
        "modulo_comprobaciones": herramientas, "modulo_diferencias": dif_mod,
        "total_diferencias": sum(len(f["diferencias"]) for f in formularios.values()) + len(dif_mod),
    }
    (d / modulo / "VERIFICACION.json").write_text(json.dumps(r, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (d / modulo / "VERIFICACION.md").write_text(_markdown(r), encoding="utf-8")
    return r


_NOMBRES = {"cobertura": "Cobertura 0/0", "tareas": "Tareas para la IA cerradas", "pendiente_humano": "Sin pendientes humanos",
            "archivos": "Archivos del manifiesto", "origen": "`Origen:` en el código manual", "rutas_citadas": "Rutas citadas",
            "no_migrado_con_razon": "«no migrado» con razón", "sombra": "Sombra sin diferencias"}


def _markdown(r: dict) -> str:
    l = [f"# Verificación — módulo {r['modulo']} (destino {r['destino']})", "",
         "Generado por `legacy-extractor verificar` (comprobación estructural, sin IA ni red). "
         f"Diferencias: **{r['total_diferencias']}**.", ""]
    for nombre, f in r["formularios"].items():
        l += [f"## {nombre}", "", "| Comprobación | Resultado |", "|---|---|"]
        l += [f"| {_NOMBRES[k]} | {'ok' if n == 0 else f'{n} diferencias'} |" for k, n in f["comprobaciones"].items()]
        l += [f"| Sombra | {f['sombra']} |", ""]
        if f["diferencias"]:
            l += ["Diferencias:", ""] + [f"- {x}" for x in f["diferencias"]] + [""]
    l += ["## Módulo", "", "| Comprobación | Resultado |", "|---|---|"]
    l += [f"| {k} | {v} |" for k, v in r["modulo_comprobaciones"].items()] + [""]
    l += [f"- {x}" for x in r["modulo_diferencias"]]
    return "\n".join(l).rstrip() + "\n"
