"""Catálogo de patrones: carga, validación y capas (cliente → acselx → base).

Cada patrón es un YAML (formato en docs/superpowers/specs/2026-12-09-pipeline-hibrido-design.md §5.2):

    id: tecla_desactivada            # minúsculas, dígitos y "_"; único por capa
    version: 1
    estado: verificado               # candidato | verificado | obsoleto (solo "verificado" se usa al clasificar)
    categoria: mecanico              # mecanico (se genera) | delegacion (solo llama rutinas: la lógica está en ellas)
    descripcion: ...
    aplica_a: {triggers: [KEY-*], nivel: [formulario, bloque, item]}   # o {unidades: [procedimiento, funcion]}
    firma: "NULL ;"                  # o lista de firmas alternativas (patrones/firma.py)
    restricciones: [{item_no_base_datos: "{destino}"}]                  # opcional; ver RESTRICCIONES:
        # item_no_base_datos: el ítem no es de base de datos   item_existe: es un ítem de un bloque del formulario
        # item_del_bloque: es un ítem del bloque del trigger    item_actual: es el ítem del trigger
        # tabla_existe: está en la instantánea de BD (sin instantánea no se comprueba)
    destinos: {react: "...", apex: "..."}                               # equivalencia en texto (plantillas: paso 12c)
    prioridad: 100                   # opcional; menor = se prueba antes dentro de la capa
    evidencia: {formularios: 3}      # opcional; solo cifras (la llena `patrones proponer`)

Un catálogo o una configuración de cliente con errores detiene la ejecución antes de clasificar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .firma import ErrorFirma, Firma, compilar

CAPAS = ("cliente", "acselx", "base")
ESTADOS = ("candidato", "verificado", "obsoleto")
CATEGORIAS = ("mecanico", "delegacion")
NIVELES = ("formulario", "bloque", "item")
TIPOS_UNIDAD = ("procedimiento", "funcion", "paquete_especificacion", "paquete_cuerpo", "tipo", "desconocido")
RESTRICCIONES = ("item_no_base_datos", "item_existe", "item_del_bloque", "item_actual", "tabla_existe")
_CLAVES = {"id", "version", "estado", "categoria", "descripcion", "aplica_a", "firma", "restricciones", "destinos", "prioridad", "evidencia"}
_ID = re.compile(r"^[a-z][a-z0-9_]*$")
_REF = re.compile(r"^\{([a-z][a-z0-9_]*)\}$")


class ErrorCatalogo(ValueError):
    pass


@dataclass
class Patron:
    id: str
    version: int
    estado: str
    categoria: str
    descripcion: str
    triggers: tuple[str, ...]
    niveles: tuple[str, ...]
    unidades: tuple[str, ...]
    firmas: tuple[Firma, ...]
    restricciones: tuple[tuple[str, str], ...]
    destinos: dict[str, str]
    prioridad: int
    capa: str
    archivo: str

    @property
    def ref(self) -> str:
        return f"{self.id}@{self.version}"


def _lista(v, campo: str, err) -> tuple[str, ...]:
    if v is None:
        return ()
    if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
        raise err(f"'{campo}' debe ser una lista de textos")
    return tuple(v)


def cargar_patron(ruta: Path, capa: str) -> Patron:
    def err(msg: str) -> ErrorCatalogo:
        return ErrorCatalogo(f"{ruta}: {msg}")

    try:
        d = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise err(f"YAML inválido: {e}") from None
    if not isinstance(d, dict):
        raise err("se esperaba un diccionario")
    if extra := set(d) - _CLAVES:
        raise err(f"claves desconocidas: {', '.join(sorted(extra))}")
    for k in ("id", "version", "estado", "categoria", "descripcion", "aplica_a", "firma"):
        if k not in d:
            raise err(f"falta '{k}'")
    if not isinstance(d["id"], str) or not _ID.match(d["id"]):
        raise err("'id' debe ir en minúsculas, dígitos y '_'")
    if ruta.stem != d["id"]:
        raise err(f"el archivo debe llamarse {d['id']}.yaml")
    if not isinstance(d["version"], int) or d["version"] < 1:
        raise err("'version' debe ser un entero ≥ 1")
    if d["estado"] not in ESTADOS:
        raise err(f"'estado' debe ser uno de {ESTADOS}")
    if d["categoria"] not in CATEGORIAS:
        raise err(f"'categoria' debe ser una de {CATEGORIAS}")
    ap = d["aplica_a"]
    if not isinstance(ap, dict) or set(ap) - {"triggers", "nivel", "unidades"}:
        raise err("'aplica_a' admite solo triggers, nivel y unidades")
    triggers = tuple(t.upper() for t in _lista(ap.get("triggers"), "aplica_a.triggers", err))
    niveles = _lista(ap.get("nivel"), "aplica_a.nivel", err) or (NIVELES if triggers else ())
    unidades = _lista(ap.get("unidades"), "aplica_a.unidades", err)
    if not triggers and not unidades:
        raise err("'aplica_a' necesita triggers o unidades")
    if bad := [n for n in niveles if n not in NIVELES] + [u for u in unidades if u not in TIPOS_UNIDAD]:
        raise err(f"valores desconocidos en aplica_a: {', '.join(bad)}")
    textos = d["firma"] if isinstance(d["firma"], list) else [d["firma"]]
    if not textos or not all(isinstance(t, str) and t.strip() for t in textos):
        raise err("'firma' debe ser un texto o una lista de textos")
    firmas = []
    for n, t in enumerate(textos, 1):
        try:
            firmas.append(compilar(t))
        except ErrorFirma as e:
            raise err(f"firma {n}: {e}") from None
    restricciones = []
    for r in d.get("restricciones") or []:
        if not isinstance(r, dict) or len(r) != 1:
            raise err("cada restricción es {nombre: \"{captura}\"}")
        (nombre, valor), = r.items()
        m = _REF.match(str(valor))
        if nombre not in RESTRICCIONES or not m:
            raise err(f"restricción inválida {nombre}: {valor} (conocidas: {', '.join(RESTRICCIONES)})")
        if faltan := [n for n, f in enumerate(firmas, 1) if m.group(1) not in f.capturas()]:
            raise err(f"la restricción {nombre} usa {{{m.group(1)}}}, que no captura la firma {faltan[0]}")
        restricciones.append((nombre, m.group(1)))
    destinos = d.get("destinos") or {}
    if not isinstance(destinos, dict) or not all(isinstance(v, str) for v in destinos.values()):
        raise err("'destinos' debe ser {destino: equivalencia en texto}")
    prioridad = d.get("prioridad", 100)
    if not isinstance(prioridad, int):
        raise err("'prioridad' debe ser un entero")
    return Patron(
        id=d["id"], version=d["version"], estado=d["estado"], categoria=d["categoria"], descripcion=str(d["descripcion"]),
        triggers=triggers, niveles=tuple(niveles), unidades=unidades, firmas=tuple(firmas),
        restricciones=tuple(restricciones), destinos=dict(destinos), prioridad=prioridad, capa=capa, archivo=ruta.as_posix(),
    )


def _capa(carpeta: Path, capa: str) -> dict[str, Patron]:
    patrones: dict[str, Patron] = {}
    for ruta in sorted(carpeta.rglob("*.yaml")) if carpeta.is_dir() else []:
        p = cargar_patron(ruta, capa)
        if p.id in patrones:
            raise ErrorCatalogo(f"{ruta}: id '{p.id}' repetido en la capa {capa} (también en {patrones[p.id].archivo})")
        patrones[p.id] = p
    return patrones


def cargar(catalogo: Path, cliente: Path | None = None) -> list[Patron]:
    """Patrones verificados en orden de búsqueda: cliente, acselx, base; dentro de cada capa por (prioridad, id).

    Un id de una capa superior reemplaza al de las inferiores. `cliente/desactivar.yaml` ({desactivar: [ids]})
    quita patrones por id.
    """
    if not (catalogo / "base").is_dir():
        raise ErrorCatalogo(f"{catalogo}: no es un catálogo (falta la carpeta base/)")
    capas = {"base": _capa(catalogo / "base", "base"), "acselx": _capa(catalogo / "acselx", "acselx"),
             "cliente": _capa(cliente / "patrones", "cliente") if cliente else {}}
    desactivar: set[str] = set()
    if cliente and (ruta := cliente / "desactivar.yaml").is_file():
        d = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
        if not isinstance(d, dict) or set(d) - {"desactivar"} or not isinstance(d.get("desactivar", []), list):
            raise ErrorCatalogo(f"{ruta}: se esperaba {{desactivar: [ids]}}")
        desactivar = set(d.get("desactivar") or [])
        conocidos = {i for c in capas.values() for i in c}
        if desconocidos := sorted(desactivar - conocidos):
            raise ErrorCatalogo(f"{ruta}: ids desconocidos: {', '.join(desconocidos)}")
    vistos: set[str] = set()
    salida = []
    for capa in CAPAS:
        for p in sorted(capas[capa].values(), key=lambda p: (p.prioridad, p.id)):
            if p.id in vistos:
                continue
            vistos.add(p.id)
            if p.estado == "verificado" and p.id not in desactivar:
                salida.append(p)
    return salida
