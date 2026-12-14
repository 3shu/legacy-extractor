"""Salidas de los pasos 8 y 10: grafo/, docs/, migracion/ e informes/ a partir del modelo ya fusionado.

Todo se regenera completo en cada ejecución, en orden fijo y sin fechas (idempotente).
Las plantillas jinja2 están en templates/; este módulo prepara los datos que reciben.

Reglas de negocio: se listan CANDIDATAS extraídas de forma determinista (triggers de
validación/DML/valores por defecto, código que rechaza con FORM_TRIGGER_FAILURE o
RAISE_APPLICATION_ERROR, ítems obligatorios, cálculos, relaciones, restricciones y
triggers de BD...). No se interpreta el código: una persona confirma cada regla.

informes/ (paso 10): datos por módulo para redactar el informe técnico-ejecutivo, con la
estimación de analysis/estimacion.py. Confidencial: no lleva código fuente ni valores
extraídos del código (solo nombres, métricas, riesgos y ubicaciones), y no nombra
tecnologías destino. La skill .claude/skills/informe-migracion solo lee estos archivos.
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

from jinja2 import Environment, PackageLoader, StrictUndefined
from pydantic import BaseModel

from .analysis import complejidad, estimacion, modulos
from .analysis.grafo import TIPOS_ARISTA, Grafo
from .analysis.riesgos import codigos
from .model import (
    SCHEMA_VERSION,
    Artefacto,
    Codigo,
    Elemento,
    Formulario,
    Indice,
    ObjetoBD,
    Reporte,
    Trigger,
    hijos,
)
from .plsql.analyzer import buscar_builtin

FORMATO_MANIFIESTO = "1"
FORMATO_INFORME = "1"
_RECHAZO = re.compile(r"\bRAISE\s+FORM_TRIGGER_FAILURE\b|\bRAISE_APPLICATION_ERROR\b", re.IGNORECASE)
# Triggers de Forms que suelen contener reglas de negocio (validación, DML, valores por defecto, filtros).
_TRIGGERS_REGLA = {
    "WHEN-VALIDATE-ITEM", "WHEN-VALIDATE-RECORD", "WHEN-CREATE-RECORD", "WHEN-REMOVE-RECORD",
    "PRE-INSERT", "PRE-UPDATE", "PRE-DELETE", "POST-INSERT", "POST-UPDATE", "POST-DELETE",
    "PRE-COMMIT", "POST-FORMS-COMMIT", "POST-DATABASE-COMMIT", "ON-INSERT", "ON-UPDATE", "ON-DELETE",
    "ON-LOCK", "ON-COMMIT", "KEY-COMMIT", "PRE-QUERY", "POST-QUERY", "ON-CHECK-DELETE-MASTER",
}
# Unidades que Forms genera para las relaciones maestro-detalle: no son reglas del negocio.
_GENERADAS_FORMS = {"CHECK_PACKAGE_FAILURE", "CLEAR_ALL_MASTER_DETAILS", "QUERY_MASTER_DETAILS"}
_NOT_NULL = re.compile(r'^\s*"?\w+"?\s+IS\s+NOT\s+NULL\s*$', re.IGNORECASE)


def _celda(v) -> str:
    """Valor apto para una celda de tabla Markdown."""
    return "" if v is None else str(v).replace("|", "\\|").replace("\r", "").replace("\n", " ")


def _entorno() -> Environment:
    env = Environment(
        loader=PackageLoader("legacy_extractor", "templates"),
        undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True,
    )
    env.filters["celda"] = _celda
    return env


def _elementos(nodo: BaseModel, ruta: tuple[str, ...] = ()) -> Iterator[tuple[str, Elemento]]:
    """(ruta legible, elemento) de todos los Elemento bajo `nodo`, incluido él mismo."""
    if isinstance(nodo, Elemento):
        ruta = (*ruta, nodo.nombre) if ruta or not isinstance(nodo, Artefacto) else ruta
        yield "/".join(ruta), nodo
    for _, v in hijos(nodo):
        if isinstance(v, BaseModel):
            yield from _elementos(v, ruta)


def _triggers(nodo: BaseModel, ruta: tuple[str, ...] = ()) -> Iterator[tuple[str, Trigger]]:
    for p, e in _elementos(nodo, ruta):
        if isinstance(e, Trigger):
            yield p, e


# --------------------------------------------------------------------------- reglas de negocio


def _regla(a: Artefacto, ubicacion: str, tipo: str, detalle: str, codigo: Codigo | None = None) -> dict:
    return {"artefacto": a.id, "ubicacion": ubicacion or a.nombre, "tipo": tipo, "detalle": detalle,
            "codigo": codigo.texto if codigo else None}


def reglas_negocio(a: Artefacto) -> list[dict]:
    reglas, vistos = [], set()
    for ruta, t in _triggers(a):
        if t.codigo and (t.nombre.upper() in _TRIGGERS_REGLA or _RECHAZO.search(t.codigo.texto)):
            reglas.append(_regla(a, ruta, f"trigger {t.nombre}", f"nivel {t.nivel}, ámbito {t.ambito}", t.codigo))
            vistos.add(id(t.codigo))
    for ruta, c in codigos(a):
        if id(c) not in vistos and ruta.split("/")[0].upper() not in _GENERADAS_FORMS and _RECHAZO.search(c.texto):
            reglas.append(_regla(a, ruta, "código que rechaza la operación", "FORM_TRIGGER_FAILURE / RAISE_APPLICATION_ERROR", c))
    if isinstance(a, Formulario):
        for b in a.bloques:
            if b.where_defecto:
                reglas.append(_regla(a, b.nombre, "filtro del bloque", f"WHERE {b.where_defecto}"))
            for i in b.items:
                ruta = f"{b.nombre}.{i.nombre}"
                if i.obligatorio:
                    reglas.append(_regla(a, ruta, "obligatorio", "el ítem es obligatorio"))
                if i.valor_inicial:
                    reglas.append(_regla(a, ruta, "valor inicial", i.valor_inicial))
                if i.lov and i.valida_desde_lista:
                    reglas.append(_regla(a, ruta, "valor de lista", f"debe existir en la LOV {i.lov}"))
                if i.calculo:
                    c = i.calculo
                    det = c.expresion if c.modo == "formula" else f"{c.funcion_resumen}({c.bloque_resumido}.{c.item_resumido})"
                    reglas.append(_regla(a, ruta, f"cálculo ({c.modo})", det or ""))
                if i.elementos_lista:
                    reglas.append(_regla(a, ruta, "valores permitidos", ", ".join(f"{e.etiqueta}={e.valor}" for e in i.elementos_lista)))
        for r in a.relaciones:
            reglas.append(_regla(a, r.nombre, "relación maestro-detalle",
                                 f"{r.bloque_maestro} -> {r.bloque_detalle}; {r.condicion or ''}; borrado {r.borrado or 'sin dato'}"))
    elif isinstance(a, Reporte):
        for g in a.grupos:
            for c in g.columnas:
                if c.tipo == "resumen":
                    reglas.append(_regla(a, f"{g.nombre}.{c.nombre}", "resumen", f"{c.funcion_resumen}({c.columna_resumida}), reinicio {c.reinicio}"))
                elif c.funcion and id(c.funcion) not in vistos:
                    reglas.append(_regla(a, f"{g.nombre}.{c.nombre}", c.tipo, "columna calculada", c.funcion))
    elif isinstance(a, ObjetoBD):
        for c in a.columnas:
            if c.valor_defecto:
                reglas.append(_regla(a, c.nombre, "valor por defecto", c.valor_defecto))
        for r in a.restricciones:
            if r.tipo == "check" and r.condicion and not _NOT_NULL.match(r.condicion):
                reglas.append(_regla(a, r.nombre, "check", r.condicion))
            elif r.tipo in ("pk", "uk"):
                reglas.append(_regla(a, r.nombre, "unicidad" if r.tipo == "uk" else "llave primaria", ", ".join(r.columnas)))
            elif r.tipo == "fk":
                reglas.append(_regla(a, r.nombre, "llave foránea",
                                     f"({', '.join(r.columnas)}) -> {r.tabla_referenciada}({', '.join(r.columnas_referenciadas)}); borrado {r.regla_borrado or 'NO ACTION'}"))
        if a.tipo_objeto == "trigger" and a.codigo and id(a.codigo) not in vistos and not _RECHAZO.search(a.codigo.texto):
            reglas.append(_regla(a, a.nombre, "trigger de BD", f"tabla {a.tabla_trigger}", a.codigo))
    return reglas


# --------------------------------------------------------------------------- preguntas abiertas


def preguntas_abiertas(a: Artefacto, g: Grafo, modulo: str, con_valores: bool = True) -> list[str]:
    """`con_valores=False`: sin los valores de las discrepancias (pueden ser texto del código)."""
    p = []
    if a.confianza != "alta":
        p.append(f"Confianza {a.confianza} (fuentes: {', '.join(a.fuentes_usadas or [a.origen.fuente])}): conseguir el XML oficial o confirmar los datos")
    for ruta, e in _elementos(a):
        lugar = ruta or a.nombre
        p += [f"{lugar}: no se extrajo '{n.campo}': {n.razon}" for n in e.no_extraido]
        p += [f"{lugar}: '{d.campo}' difiere entre fuentes: {d.fuente_elegida}={d.valor_elegido!r} (elegido), "
              f"{d.fuente_descartada}={d.valor_descartado!r}" if con_valores else
              f"{lugar}: '{d.campo}' difiere entre fuentes ({d.fuente_elegida} elegido, {d.fuente_descartada} descartado)"
              for d in e.discrepancias]
    no_resueltas: dict[str, list[str]] = {}
    for destino, tipo, ev in g.salientes(a.id):
        if not g.nodos[destino]["resuelto"]:
            no_resueltas.setdefault(destino, []).append(f"{TIPOS_ARISTA[tipo]} en {ev[0]}{' y otros' if len(ev) > 1 else ''}")
    for destino, usos in no_resueltas.items():
        n = g.nodos[destino]
        p.append(f"{n['tipo']} {n['nombre']} no está en la entrada ({'; '.join(usos)}): agregarlo o confirmar que es externo")
    for ruta, c in codigos(a):
        p += [f"{ruta or a.nombre} (línea {h.linea}): rutina desconocida {h.simbolo}: agregarla a builtins.yaml o a la entrada"
              for h in c.hallazgos if h.categoria == "desconocido"]
    if modulo in (modulos.SIN_ASIGNAR, modulos.SIN_REFERENCIAS):
        p.append(f"Módulo {modulo}: {modulos.DESCRIPCIONES[modulo]}")
    return list(dict.fromkeys(p))


# --------------------------------------------------------------------------- datos por artefacto y módulo


def _builtins(arts: list[Artefacto]) -> list[dict]:
    usos: dict[str, dict] = {}
    for a in arts:
        for _, c in codigos(a):
            for h in c.hallazgos:
                info = buscar_builtin(h.simbolo)
                if info and h.categoria not in ("llamada", "desconocido"):
                    u = usos.setdefault(h.simbolo, {"simbolo": h.simbolo, "categoria": info["categoria"], "riesgo": info.get("riesgo"),
                                                     "nestjs": info.get("nestjs"), "react": info.get("react"), "usos": 0, "artefactos": []})
                    u["usos"] += 1
                    if a.id not in u["artefactos"]:
                        u["artefactos"].append(a.id)
    return [usos[k] for k in sorted(usos)]


class _Datos:
    """Todo lo calculado una vez: complejidad, módulo, preguntas y reglas por artefacto."""

    def __init__(self, artefactos: list[Artefacto], g: Grafo, indice: Indice, cfg: dict | None):
        self.arts = {a.id: a for a in artefactos}
        self.g = g
        self.entradas = {e.id: e for e in indice.artefactos}
        self.asignacion = modulos.asignar(artefactos, g, cfg)
        self.submodulos = modulos.submodulos(artefactos, g, cfg, self.asignacion)
        self.cfg = cfg or {}
        self.descripciones = modulos.descripciones(self.asignacion, cfg)
        self.origen_modulos = "configuración" if cfg else "propuesta automática por grafo"
        self.compl = {}
        for a in artefactos:
            m = complejidad.medidas(a, g)
            pts = complejidad.puntos(m)
            self.compl[a.id] = {"puntos": pts, "nivel": complejidad.nivel(pts), "medidas": m}
        self.preguntas = {a.id: preguntas_abiertas(a, g, self.asignacion[a.id]) for a in artefactos}
        self.reglas = {a.id: reglas_negocio(a) for a in artefactos}
        self.modulos: dict[str, list[str]] = {}
        for i in sorted(self.asignacion):
            self.modulos.setdefault(self.asignacion[i], []).append(i)

    def doc(self, i: str) -> str:
        return "artefactos/" + self.entradas[i].archivo_modelo.removesuffix(".json") + ".md"

    def resumen(self, i: str) -> dict:
        a, e = self.arts[i], self.entradas[i]
        return {"id": i, "tipo": a.tipo_objeto if isinstance(a, ObjetoBD) else a.tipo, "nombre": a.nombre,
                "modulo": self.asignacion[i], "archivo_modelo": f"modelo/{e.archivo_modelo}", "doc": f"docs/{self.doc(i)}",
                "archivos_origen": e.archivos_origen, "fuentes": e.fuentes_usadas, "confianza": a.confianza,
                "complejidad": self.compl[i], "riesgos": [{"tipo": r.tipo, "nivel": r.nivel} for r in a.riesgos],
                "preguntas_abiertas": len(self.preguntas[i]),
                **({"submodulo": sm} if (sm := self.submodulos.get(i)) else {})}

    def puntos_modulo(self, m: str) -> dict:
        pts = round(sum(self.compl[i]["puntos"] for i in self.modulos[m]), 1)
        return {"puntos": pts, "nivel": complejidad.nivel(pts)}

    def relaciones(self, i: str) -> dict:
        def fila(otro: str, tipo: str, ev: list[str]) -> dict:
            n = self.g.nodos[otro]
            return {"id": otro, "nombre": n["nombre"], "tipo_nodo": n["tipo"], "resuelto": n["resuelto"],
                    "relacion": tipo, "modulo": self.asignacion.get(otro), "evidencias": ev}
        return {"salientes": [fila(*x) for x in self.g.salientes(i)], "entrantes": [fila(*x) for x in self.g.entrantes(i)]}

    def manifiesto(self, m: str) -> dict:
        ids = self.modulos[m]
        propios = set(ids)
        externas, usado_por, tablas = [], [], {}
        for i in ids:
            rel = self.relaciones(i)
            for r in rel["salientes"]:
                if r["relacion"] in ("lee", "escribe", "referencia") or r["tipo_nodo"] in ("tabla", "vista", "sinonimo"):
                    t = tablas.setdefault(r["id"], {"id": r["id"], "nombre": r["nombre"], "resuelto": r["resuelto"],
                                                    "modulo": r["modulo"], "acceso": [], "usado_por": []})
                    t["acceso"] = sorted(set(t["acceso"]) | {r["relacion"]})
                    t["usado_por"] = sorted(set(t["usado_por"]) | {i})
                if r["id"] not in propios:
                    externas.append({"origen": i, "destino": r["id"], "relacion": r["relacion"], "modulo_destino": r["modulo"], "resuelto": r["resuelto"]})
            usado_por += [{"origen": r["id"], "modulo_origen": r["modulo"], "destino": i, "relacion": r["relacion"]}
                          for r in rel["entrantes"] if r["id"] not in propios]
        return {
            "formato_manifiesto": FORMATO_MANIFIESTO,
            "schema_version": SCHEMA_VERSION,
            "modulo": m,
            "descripcion": self.descripciones.get(m, ""),
            "origen_modulo": self.origen_modulos,
            "complejidad": self.puntos_modulo(m),
            "artefactos": [self.resumen(i) for i in ids],
            "tablas": [tablas[k] for k in sorted(tablas)],
            "dependencias_externas": externas,
            "usado_por": usado_por,
            "builtins": _builtins([self.arts[i] for i in ids]),
            "riesgos": [{"artefacto": i, "tipo": r.tipo, "nivel": r.nivel, "descripcion": r.descripcion, "evidencias": r.evidencias}
                        for i in ids for r in self.arts[i].riesgos],
            "reglas_negocio": len([r for i in ids for r in self.reglas[i]]),
            "preguntas_abiertas": [{"artefacto": i, "pregunta": q} for i in ids for q in self.preguntas[i]],
        }


    def horas(self, i: str, modo: str = "asistida") -> dict:
        a = self.arts[i]
        if isinstance(a, ObjetoBD):
            return estimacion.artefacto("objeto_bd", self.compl[i]["nivel"], [], modo)
        if a.tipo == "libreria" and a.nombre.upper() in estimacion.config()["librerias_estandar"]:
            return estimacion.artefacto("libreria_estandar", self.compl[i]["nivel"], [], modo)  # se reemplaza: sin riesgos
        return estimacion.artefacto(a.tipo, self.compl[i]["nivel"], [r.nivel for r in a.riesgos], modo)

    def informe(self, m: str, man: dict) -> dict:
        """Datos del informe del módulo `m`, sin código fuente (ver docstring del módulo)."""
        ids = self.modulos[m]
        subs_cfg = self.cfg.get(m, {}).get("submodulos", {})
        arts = [{"id": i, "tipo": r["tipo"], "nombre": r["nombre"], "submodulo": self.submodulos.get(i),
                 "confianza": r["confianza"], "complejidad": r["complejidad"], "riesgos": r["riesgos"],
                 "preguntas_abiertas": len(self.preguntas[i]), "reglas_negocio": len(self.reglas[i]), "horas": self.horas(i)}
                for i, r in zip(ids, man["artefactos"])]

        def resumen(lista: list[dict]) -> dict:
            def contar(clave) -> dict:
                c: dict[str, int] = {}
                for a in lista:
                    c[clave(a)] = c.get(clave(a), 0) + 1
                return dict(sorted(c.items()))
            return {"artefactos": len(lista), "por_tipo": contar(lambda a: a["tipo"]),
                    "por_nivel": contar(lambda a: a["complejidad"]["nivel"]),
                    "lineas_codigo": sum(a["complejidad"]["medidas"].get("lineas_codigo", 0) for a in lista),
                    "puntos": round(sum(a["complejidad"]["puntos"] for a in lista), 1),
                    "reglas_negocio": sum(a["reglas_negocio"] for a in lista),
                    "preguntas_abiertas": sum(a["preguntas_abiertas"] for a in lista),
                    "riesgos": {n: sum(r["nivel"] == n for a in lista for r in a["riesgos"]) for n in ("alto", "medio", "bajo")},
                    "estimacion": estimacion.total([a["horas"] for a in lista])}

        nombres_sub = list(subs_cfg) + ([None] if any(a["submodulo"] is None for a in arts) and subs_cfg else [])
        submods = [{"nombre": s or "COMUN", "descripcion": str(subs_cfg[s].get("descripcion") or "") if s else
                    "Parte común del módulo: usado por varios submódulos o sin submódulo propio",
                    **resumen([a for a in arts if a["submodulo"] == s])} for s in nombres_sub]
        relacionados: dict[str, int] = {}
        for e in man["dependencias_externas"]:
            clave = e["modulo_destino"] or "NO_EN_LA_ENTRADA"
            relacionados[clave] = relacionados.get(clave, 0) + 1
        return {
            "formato_informe": FORMATO_INFORME,
            "schema_version": SCHEMA_VERSION,
            "modulo": m,
            "descripcion": man["descripcion"],
            "origen_modulo": man["origen_modulo"],
            "aviso_estimacion": "SUPUESTO: horas calibradas con un solo módulo real (desvío ±15 %); "
                                "pueden variar según la complejidad del proyecto (data/estimacion.yaml)",
            "resumen": resumen(arts),
            "submodulos": submods,
            "artefactos": arts,
            "tablas": man["tablas"],
            "modulos_relacionados": [{"modulo": k, "dependencias": v} for k, v in sorted(relacionados.items())],
            "dependencias_externas": man["dependencias_externas"],
            "usado_por": man["usado_por"],
            "builtins": [{k: b[k] for k in ("simbolo", "categoria", "riesgo", "usos", "artefactos")} for b in man["builtins"]],
            "riesgos": man["riesgos"],
            "preguntas_abiertas": [{"artefacto": i, "pregunta": q} for i in ids
                                   for q in preguntas_abiertas(self.arts[i], self.g, m, con_valores=False)],
        }


# --------------------------------------------------------------------------- escritura


def _escribir(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


def _json(datos) -> str:
    return json.dumps(datos, indent=2, ensure_ascii=False) + "\n"


def generar(artefactos: list[Artefacto], g: Grafo, indice: Indice, salida: Path, cfg_modulos: dict | None = None) -> dict[str, str]:
    """Escribe grafo/, docs/ y migracion/ en `salida` (borra lo anterior). Devuelve id -> módulo."""
    for carpeta in ("grafo", "docs", "migracion", "informes"):
        shutil.rmtree(salida / carpeta, ignore_errors=True)
    d = _Datos(artefactos, g, indice, cfg_modulos)
    env = _entorno()

    def render(plantilla: str, **ctx) -> str:
        return env.get_template(plantilla).render(schema_version=SCHEMA_VERSION, tipos_arista=TIPOS_ARISTA, **ctx)

    _escribir(salida / "grafo" / "grafo.json", _json({"schema_version": SCHEMA_VERSION, **g.a_dict()}))
    _escribir(salida / "grafo" / "grafo.dot", g.a_dot())

    resumenes = [d.resumen(i) for i in sorted(d.arts)]
    mods = [{"nombre": m, "descripcion": d.descripciones.get(m, ""), "artefactos": len(d.modulos[m]), **d.puntos_modulo(m)}
            for m in sorted(d.modulos)]
    docs = salida / "docs"
    _escribir(docs / "INVENTARIO.md", render("inventario.md.j2", artefactos=resumenes, modulos=mods, origen_modulos=d.origen_modulos))
    _escribir(docs / "COMPLEJIDAD.md", render("complejidad.md.j2", artefactos=sorted(resumenes, key=lambda r: (-r["complejidad"]["puntos"], r["id"])),
                                              modulos=sorted(mods, key=lambda m: (-m["puntos"], m["nombre"])), config=complejidad.config()))
    riesgos = [{"artefacto": a.id, "modulo": d.asignacion[a.id], "doc": d.doc(a.id), **r.model_dump()} for a in d.arts.values() for r in a.riesgos]
    _escribir(docs / "RIESGOS.md", render("riesgos.md.j2", riesgos=sorted(riesgos, key=lambda r: ({"alto": 0, "medio": 1, "bajo": 2}[r["nivel"]], r["tipo"], r["artefacto"]))))
    _escribir(docs / "PREGUNTAS_ABIERTAS.md", render("preguntas.md.j2", modulos=[
        {"nombre": m, "artefactos": [{"id": i, "doc": d.doc(i), "preguntas": d.preguntas[i]} for i in d.modulos[m] if d.preguntas[i]]}
        for m in sorted(d.modulos)]))
    for i, a in d.arts.items():
        _escribir(docs / d.doc(i), render("artefacto.md.j2", a=a, r=d.resumen(i), rel=d.relaciones(i), reglas=d.reglas[i],
                                         preguntas=d.preguntas[i], codigos=list(codigos(a))))
    informes, interna = [], {}
    for m in sorted(d.modulos):
        man = d.manifiesto(m)
        reglas = [dict(r, doc=d.doc(r["artefacto"])) for i in d.modulos[m] for r in d.reglas[i]]
        _escribir(docs / "modulos" / m / "REGLAS_DE_NEGOCIO.md", render("reglas.md.j2", modulo=m, descripcion=man["descripcion"], reglas=reglas))
        _escribir(salida / "migracion" / f"manifiesto_{m}.json", _json(man))
        _escribir(salida / "migracion" / f"manifiesto_{m}.md", render("manifiesto.md.j2", m=man))
        inf = d.informe(m, man)
        informes.append(inf)
        # Seguimiento interno (no va a informes/): asistida frente a tradicional.
        trad = {i: d.horas(i, "tradicional") for i in d.modulos[m]}
        interna[m] = {"asistida": inf["resumen"]["estimacion"]["total_horas"],
                      "tradicional": estimacion.total(list(trad.values()))["total_horas"],
                      "artefactos": [{"id": a["id"], "asistida": a["horas"]["esperado"], "tradicional": trad[a["id"]]["esperado"]}
                                     for a in inf["artefactos"] if trad[a["id"]]["esperado"]]}
        _escribir(salida / "informes" / m / "datos_informe.json", _json(inf))
        _escribir(salida / "informes" / m / "BORRADOR.md", render("informe.md.j2", i=inf))
    cliente = {"formato_informe": FORMATO_INFORME, "schema_version": SCHEMA_VERSION,
               "aviso_estimacion": informes[0]["aviso_estimacion"] if informes else "",
               "modulos": [{"modulo": i["modulo"], "descripcion": i["descripcion"], **{k: i["resumen"][k] for k in
                            ("artefactos", "puntos", "lineas_codigo", "riesgos", "preguntas_abiertas", "estimacion")}} for i in informes],
               "total": estimacion.total([i["resumen"]["estimacion"]["construccion"] for i in informes])}
    _escribir(salida / "migracion" / "estimacion_interna.json", _json(interna))
    _escribir(salida / "informes" / "resumen_cliente.json", _json(cliente))
    _escribir(salida / "informes" / "RESUMEN_CLIENTE.md", render("resumen_cliente.md.j2", c=cliente))
    return d.asignacion
