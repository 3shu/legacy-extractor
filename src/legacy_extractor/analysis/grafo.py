"""Grafo de dependencias entre artefactos (paso 8).

Nodos: artefactos del modelo y referencias no resueltas (tablas, rutinas, formularios...
que se usan pero no están en la entrada; `resuelto: false`). Aristas dirigidas con tipo y
evidencias (dónde se detectó). Fuentes de las aristas:

- Hallazgos del analizador PL/SQL de todo el código: navegación (CALL_FORM...), consultas
  (lee/escribe tabla, usa secuencia) y llamadas a rutinas de librerías o de la BD.
- Estructura: menú del formulario, librerías adjuntas, fuente de datos y destino DML de
  los bloques, consultas de LOV y de reportes, objetos Report, opciones de menú, y en la
  BD dependencias, tabla del trigger y llaves foráneas.

Resolución por nombre en mayúsculas (sin ruta ni extensión). Una tabla sin esquema se
resuelve si hay un solo objeto con ese nombre; si hay varios queda sin resolver (ambigua).
Determinista: nodos y aristas ordenados.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..model import Artefacto, Bloque, Formulario, Libreria, Menu, ObjetoBD, Reporte
from .riesgos import codigos

TIPOS_ARISTA = {
    "navega": "navega a",
    "usa_menu": "usa el menú",
    "adjunta": "adjunta la librería",
    "lee": "lee",
    "escribe": "escribe",
    "usa_secuencia": "usa la secuencia",
    "llama": "llama a",
    "ejecuta_reporte": "ejecuta el reporte",
    "depende": "depende de (BD)",
    "cuerpo": "se implementa en el cuerpo",
    "dispara": "dispara el trigger",
    "referencia": "llave foránea a",
}

_ESCRIBE = {"INSERT", "UPDATE", "DELETE", "MERGE"}
_TABLAS_RELACION = ("tabla", "vista", "sinonimo")
_RUTINAS_BD = ("paquete", "procedimiento", "funcion", "tipo")
_TIPO_DEPENDENCIA = {
    "TABLE": "tabla", "VIEW": "vista", "PACKAGE": "paquete", "PACKAGE BODY": "cuerpo_paquete",
    "PROCEDURE": "procedimiento", "FUNCTION": "funcion", "TRIGGER": "trigger", "TYPE": "tipo",
    "TYPE BODY": "cuerpo_tipo", "SEQUENCE": "secuencia", "SYNONYM": "sinonimo",
}
# ponytail: regex FROM/JOIN, techo: no ve tablas separadas por coma ni subconsultas anidadas.
_FROM = re.compile(r"\b(?:FROM|JOIN)\s+([A-Za-z_][\w$#]*(?:\.[A-Za-z_][\w$#]*)?)", re.IGNORECASE)
_NO_TABLAS = {"DUAL"}
# Menús que trae Forms (propiedad MenuModule por defecto): no son módulos del sistema.
_MENUS_FORMS = {"DEFAULT", "DEFAULT&SMARTBAR"}
# Subprogramas declarados dentro del código (anidados o privados de un cuerpo de paquete).
_DECLARADA = re.compile(r"\b(?:PROCEDURE|FUNCTION)\s+([A-Za-z_][\w$#]*)", re.IGNORECASE)


def tablas_sql(sql: str | None) -> list[str]:
    """Tablas tras FROM/JOIN de una consulta, en orden y sin repetir."""
    vistas: list[str] = []
    for m in _FROM.finditer(sql or ""):
        t = m.group(1).upper()
        if t not in _NO_TABLAS and t not in vistas:
            vistas.append(t)
    return vistas


def _nombre(ref: str) -> str:
    """Nombre de módulo desde una referencia con ruta o extensión: 'C:\\x\\Lib.pll' -> 'LIB'."""
    return re.split(r"[\\/]", ref.strip())[-1].rsplit(".", 1)[0].upper()


@dataclass
class Grafo:
    nodos: dict[str, dict] = field(default_factory=dict)
    aristas: dict[tuple[str, str, str], list[str]] = field(default_factory=dict)

    def _indices(self) -> tuple[dict, dict]:
        # se arma al consultar el grafo ya construido; se rehace si cambió el número de aristas
        if getattr(self, "_idx", (None, -1))[1] != len(self.aristas):
            sal: dict[str, list] = {}
            ent: dict[str, list] = {}
            for (o, d, t), ev in sorted(self.aristas.items()):
                sal.setdefault(o, []).append((d, t, ev))
                ent.setdefault(d, []).append((o, t, ev))
            self._idx = ((sal, ent), len(self.aristas))
        return self._idx[0]

    def salientes(self, nodo: str) -> list[tuple[str, str, list[str]]]:
        return self._indices()[0].get(nodo, [])

    def entrantes(self, nodo: str) -> list[tuple[str, str, list[str]]]:
        return self._indices()[1].get(nodo, [])

    def a_dict(self) -> dict:
        return {
            "nodos": [self.nodos[k] for k in sorted(self.nodos)],
            "aristas": [
                {"origen": o, "destino": d, "tipo": t, "evidencias": ev}
                for (o, d, t), ev in sorted(self.aristas.items())
            ],
        }

    def a_dot(self) -> str:
        formas = {"formulario": "box", "menu": "folder", "reporte": "note", "libreria": "component",
                  "biblioteca_objetos": "component", "tabla": "cylinder", "vista": "cylinder"}
        lineas = ["digraph legacy_extractor {", "  rankdir=LR;", '  node [fontname="Helvetica", fontsize=10];']
        for n in self.a_dict()["nodos"]:
            estilo = "" if n["resuelto"] else ', style=dashed, color=gray50'
            lineas.append(f'  "{n["id"]}" [label="{n["nombre"]}\\n({n["tipo"]})", shape={formas.get(n["tipo"], "ellipse")}{estilo}];')
        for (o, d, t) in sorted(self.aristas):
            lineas.append(f'  "{o}" -> "{d}" [label="{t}"];')
        return "\n".join(lineas) + "\n}\n"


class _Constructor:
    def __init__(self, artefactos: list[Artefacto]):
        self.g = Grafo()
        self.ids = {a.id for a in artefactos}
        self.tablas: dict[str, list[str]] = {}  # NOMBRE y ESQ.NOMBRE -> ids
        self.secuencias: dict[str, list[str]] = {}
        self.rutinas_bd: dict[str, list[str]] = {}
        self.unidades_lib: dict[str, list[str]] = {}  # unidad de librería -> ids de librería
        indices = {"secuencia": self.secuencias} | dict.fromkeys(_TABLAS_RELACION, self.tablas) | dict.fromkeys(_RUTINAS_BD, self.rutinas_bd)
        for a in artefactos:
            tipo = a.tipo_objeto if isinstance(a, ObjetoBD) else a.tipo
            self.g.nodos[a.id] = {"id": a.id, "tipo": tipo, "nombre": a.nombre, "resuelto": True}
            if isinstance(a, ObjetoBD):
                destino = indices.get(a.tipo_objeto)
                if destino is not None:
                    for clave in (a.nombre.upper(), f"{a.esquema}.{a.nombre}".upper()):
                        destino.setdefault(clave, []).append(a.id)
            elif isinstance(a, Libreria):
                for u in a.unidades_programa:
                    self.unidades_lib.setdefault(u.nombre.upper(), []).append(a.id)

    def arista(self, origen: str, destino: str, tipo: str, evidencia: str) -> None:
        if origen == destino:
            return
        for n in (origen, destino):
            if n not in self.g.nodos:
                clase, _, nombre = n.partition(":")
                self.g.nodos[n] = {"id": n, "tipo": clase, "nombre": nombre, "resuelto": False}
        ev = self.g.aristas.setdefault((origen, destino, tipo), [])
        if evidencia not in ev:
            ev.append(evidencia)

    def _unico(self, indice: dict[str, list[str]], nombre: str, clase: str) -> str:
        ids = indice.get(nombre.upper(), [])
        return ids[0] if len(ids) == 1 else f"{clase}:{nombre.upper()}"

    def tabla(self, a: Artefacto, nombre: str, tipo: str, ev: str) -> None:
        self.arista(a.id, self._unico(self.tablas, nombre, "tabla"), tipo, ev)

    def rutina(self, a: Artefacto, simbolo: str, locales: set[str], ev: str) -> None:
        partes = simbolo.upper().split(".")
        if partes[0] in locales:
            return
        libs = self.unidades_lib.get(partes[0], [])
        adjuntas = {f"libreria:{_nombre(x)}" for x in getattr(a, "librerias_adjuntas", [])}
        libs = [x for x in libs if x in adjuntas] or libs
        if libs:
            for lib in libs:
                self.arista(a.id, lib, "llama", ev)
            return
        # PAQUETE.RUTINA, ESQUEMA.RUTINA o ESQUEMA.PAQUETE.RUTINA
        # (los cuerpos no están en el índice: la arista va a la especificación)
        for n in (2, 1):
            clave = ".".join(partes[:n])
            if clave in self.rutinas_bd:
                self.arista(a.id, self._unico(self.rutinas_bd, clave, "rutina"), "llama", ev)
                return
        self.arista(a.id, f"rutina:{partes[0]}", "llama", ev)

    def codigo(self, a: Artefacto) -> None:
        cods = list(codigos(a))
        locales = {u.nombre.upper() for u in getattr(a, "unidades_programa", [])}
        locales |= {m.upper() for _, c in cods for m in _DECLARADA.findall(c.texto)}
        if isinstance(a, ObjetoBD):
            locales.add(a.nombre.upper())
        for ruta, cod in cods:
            for h in cod.hallazgos:
                ev = f"{ruta or a.nombre} (línea {h.linea})"
                if h.categoria == "navegacion" and h.valor:
                    self.arista(a.id, f"formulario:{_nombre(h.valor)}", "navega", ev)
                elif h.categoria == "consulta" and h.valor and h.valor.upper() not in _NO_TABLAS:
                    if h.simbolo == "SECUENCIA":
                        self.arista(a.id, self._unico(self.secuencias, h.valor, "secuencia"), "usa_secuencia", ev)
                    else:
                        self.tabla(a, h.valor, "escribe" if h.simbolo in _ESCRIBE else "lee", ev)
                elif h.categoria == "llamada":
                    self.rutina(a, h.simbolo, locales, ev)

    def bloque(self, a: Formulario, b: Bloque) -> None:
        ev = f"bloque {b.nombre}"
        f = b.fuente_datos
        if f and f.nombre and f.tipo in ("tabla", "vista"):
            self.tabla(a, f.nombre, "lee", ev)
        elif f and f.tipo == "from_query":
            for t in tablas_sql(f.texto):
                self.tabla(a, t, "lee", ev)
        elif f and f.nombre and f.tipo == "procedimiento":
            self.rutina(a, f.nombre, set(), ev)
        destino = b.dml_target or (f.nombre if f and f.tipo == "tabla" else None)
        if destino and not b.es_control and (b.permite_insercion or b.permite_actualizacion or b.permite_borrado):
            self.tabla(a, destino, "escribe", ev)

    def estructura(self, a: Artefacto) -> None:
        for lib in getattr(a, "librerias_adjuntas", []):
            self.arista(a.id, f"libreria:{_nombre(lib)}", "adjunta", "librerías adjuntas")
        if isinstance(a, Formulario):
            if a.modulo_menu and a.modulo_menu.upper() not in _MENUS_FORMS:
                self.arista(a.id, f"menu:{_nombre(a.modulo_menu)}", "usa_menu", "propiedad MenuModule")
            for b in a.bloques:
                self.bloque(a, b)
            for rg in a.grupos_registros:
                for t in tablas_sql(rg.consulta):
                    self.tabla(a, t, "lee", f"grupo de registros {rg.nombre}")
            for o in a.objetos_reporte:
                if o.archivo:
                    self.arista(a.id, f"reporte:{_nombre(o.archivo)}", "ejecuta_reporte", f"objeto Report {o.nombre}")
        elif isinstance(a, Menu):
            for s in a.menus:
                for i in s.items:
                    for f in i.formularios_llamados:
                        self.arista(a.id, f"formulario:{_nombre(f)}", "navega", f"{s.nombre}/{i.nombre}")
        elif isinstance(a, Reporte):
            for c in a.consultas:
                for t in tablas_sql(c.sql):
                    self.tabla(a, t, "lee", f"consulta {c.nombre}")
        elif isinstance(a, ObjetoBD):
            for d in a.dependencias:
                tipo = _TIPO_DEPENDENCIA.get(d.tipo.upper(), "otro")
                self.arista(a.id, f"objeto_bd:{tipo}:{(d.esquema or a.esquema).upper()}.{d.nombre.upper()}", "depende", f"dependencia {d.tipo}")
            if a.tabla_trigger:  # la arista va de la tabla al trigger: el trigger sigue a su tabla
                t = a.tabla_trigger if "." in a.tabla_trigger else f"{a.esquema}.{a.tabla_trigger}"
                self.arista(self._unico(self.tablas, t, "tabla"), a.id, "dispara", "tabla del trigger")
            if a.tipo_objeto in ("cuerpo_paquete", "cuerpo_tipo"):
                spec = a.tipo_objeto.removeprefix("cuerpo_")
                self.arista(f"objeto_bd:{spec}:{a.esquema}.{a.nombre}", a.id, "cuerpo", "especificación")
            for r in a.restricciones:
                if r.tipo == "fk" and r.tabla_referenciada:
                    ref = r.tabla_referenciada if "." in r.tabla_referenciada else f"{a.esquema}.{r.tabla_referenciada}"
                    self.tabla(a, ref, "referencia", f"restricción {r.nombre}")


def construir(artefactos: list[Artefacto]) -> Grafo:
    c = _Constructor(artefactos)
    for a in artefactos:
        c.estructura(a)
        c.codigo(a)
    return c.g


def completar_adjuntada_por(artefactos: list[Artefacto], g: Grafo) -> None:
    """Llena Libreria.adjuntada_por con los artefactos que la adjuntan (campo del modelo)."""
    for a in artefactos:
        if isinstance(a, Libreria):
            a.adjuntada_por = sorted(o for o, t, _ in g.entrantes(a.id) if t == "adjunta")
