"""Extractor de reportes desde el XML de `rwconverter ... dtype=xmlfile` (.rdf -> .xml).

SUPUESTO: todo el formato. No hay Reports en la VM, así que no se ha visto un XML real de
rwconverter; la estructura sigue la documentada para el XML de Oracle Reports (DTDVersion
9.0.2.x+) y el fixture tests/fixtures/sinteticos/reportes/ está escrito a mano:
- Raíz `<report name DTDVersion before/afterReportTrigger ...>`.
- `<data>`: `userParameter`, `systemParameter`, `dataSource` (`select` en CDATA, `group` ->
  `dataItem`/`formula`/`summary`/`placeholder`), `link`. Fórmulas, resúmenes y placeholders
  de nivel reporte van directamente bajo `<data>`.
- `<layout>` -> `section` -> `body`/`margin` -> `frame`, `repeatingFrame`, `field`, `text`, ...
- `<programUnits>`: `function`/`procedure`/`packageSpec`/`packageBody` con `textSource` (CDATA).
  Triggers, fórmulas y validaciones son unidades referenciadas por nombre desde atributos.
- Grupos de una misma consulta: cada uno es hijo del anterior (grupos de corte).
Verificar con el primer XML real (Reports 12.2.1.x del cliente) y quitar los SUPUESTO.
"""

from __future__ import annotations

from pathlib import Path

from lxml import etree

from ..model import (
    Artefacto, Codigo, ColumnaReporte, ConsultaReporte, EnlaceDatos, GrupoReporte, NodoLayout,
    NoExtraido, Origen, ParametroReporte, Reporte, SalidaReporte, Trigger, UnidadPrograma,
)
from ..plsql.analyzer import analizar
from .forms_xml import _U_FFFD, _hijos, _int, _local, _no_modelados, parsear_xml

_TRIGGERS_REPORTE = {
    "beforeParameterFormTrigger": "BEFORE PARAMETER FORM",
    "afterParameterFormTrigger": "AFTER PARAMETER FORM",
    "beforeReportTrigger": "BEFORE REPORT",
    "betweenPagesTrigger": "BETWEEN PAGES",
    "afterReportTrigger": "AFTER REPORT",
}
_TIPO_UNIDAD = {"function": "funcion", "procedure": "procedimiento",
                "packageSpec": "paquete_especificacion", "packageBody": "paquete_cuerpo"}
_TIPO_COLUMNA = {"dataItem": "base", "formula": "formula", "summary": "resumen", "placeholder": "placeholder"}
_TIPO_LAYOUT = {"section": "seccion", "frame": "marco", "repeatingFrame": "repetidor", "field": "campo",
                "text": "texto", "matrix": "matriz", "image": "imagen", "line": "linea", "button": "boton",
                "graph": "grafico", "chart": "grafico"}
# Hijos de <report> que solo describen presentación o metadatos del Builder.
_IGNORADOS = {"xmlSettings", "reportPrivate", "reportHtmlEscapes", "colorPalette", "reportWebSettings"}


class _Lector:
    def __init__(self, relativa: str, sha256: str, raiz):
        self.relativa, self.sha256 = relativa, sha256
        self.unidades = {u.get("name", "").upper(): u for pu in _hijos(raiz, "programUnits") for u in pu
                         if isinstance(u.tag, str) and u.get("name")}
        self.locales = frozenset(self.unidades)
        self.usadas: set[str] = set()
        self.ne: list[NoExtraido] = []  # avisos de nodos sin no_extraido propio (layout)

    def base(self, nodo, nombre: str | None = None) -> dict:
        return {"nombre": (nombre or nodo.get("name", "")).upper(),
                "origen": Origen(fuente="xml_reportes", archivo=self.relativa, sha256=self.sha256, linea=nodo.sourceline),
                "confianza": "alta"}

    def codigo(self, unidad) -> Codigo | None:
        fuente = next(iter(_hijos(unidad, "textSource")), None)
        if fuente is None or not (fuente.text or "").strip():
            return None
        crudo = fuente.text
        texto = crudo.strip()
        linea = fuente.sourceline + crudo[: crudo.index(texto[0])].count("\n")
        return Codigo(texto=texto, lineas=texto.count("\n") + 1, linea_inicio_archivo=linea,
                      hallazgos=analizar(texto, self.locales))

    def referencia(self, nombre: str | None, campo: str, ne: list[NoExtraido]) -> Codigo | None:
        """Código de la unidad referenciada (trigger, fórmula, validación); la marca como usada."""
        if not nombre:
            return None
        u = self.unidades.get(nombre.upper())
        if u is None:
            ne.append(NoExtraido(campo=campo, razon=f"la unidad de programa {nombre!r} no está en <programUnits>"))
            return None
        self.usadas.add(nombre.upper())
        return self.codigo(u)


def _columna(lx: _Lector, nodo) -> ColumnaReporte:
    ne: list[NoExtraido] = []
    desc = next(iter(_hijos(nodo, "dataDescriptor")), None)
    tipo = _TIPO_COLUMNA[_local(nodo)]
    es_resumen = tipo == "resumen"
    return ColumnaReporte(
        **lx.base(nodo), tipo=tipo, tipo_dato=nodo.get("datatype") or nodo.get("oracleDatatype"),
        expresion_origen=None if desc is None else desc.get("expression"),
        funcion=None if es_resumen or tipo == "base" else lx.referencia(nodo.get("source"), "funcion", ne),
        funcion_resumen=nodo.get("function") if es_resumen else None,
        columna_resumida=(nodo.get("source", "").upper() or None) if es_resumen else None,
        reinicio=(nodo.get("reset", "").upper() or None) if es_resumen else None,
        no_extraido=ne,
    )


def _columnas(lx: _Lector, nodo) -> list[ColumnaReporte]:
    return [_columna(lx, h) for h in _hijos(nodo, *_TIPO_COLUMNA)]


def _parametro(lx: _Lector, nodo) -> ParametroReporte:
    ne: list[NoExtraido] = []
    lov = next(iter(_hijos(nodo, "listOfValues")), None)
    sel = None if lov is None else next(iter(_hijos(lov, "selectStatement")), None)
    return ParametroReporte(
        **lx.base(nodo), es_sistema=_local(nodo) == "systemParameter", tipo_dato=nodo.get("datatype"),
        longitud=_int(nodo.get("width")), valor_inicial=nodo.get("initialValue"),
        lov_consulta=None if sel is None else (sel.text or "").strip() or None,
        lov_valores=[] if lov is None else [v.get("value", "") for v in _hijos(lov, "listItem")],  # SUPUESTO: listItem/@value
        trigger_validacion=lx.referencia(nodo.get("validationTrigger"), "trigger_validacion", ne),
        no_extraido=ne,
    )


def _layout(lx: _Lector, nodo, zona: str | None = None) -> list[NodoLayout]:
    """Nodos con `name` -> NodoLayout; body/margin se aplanan (zona en propiedades); lo demás es decorativo."""
    nodos = []
    for h in nodo:
        if not isinstance(h.tag, str):
            continue
        tag = _local(h)
        if tag in ("body", "margin"):
            nodos += _layout(lx, h, tag)
        elif h.get("name"):
            props = {k: v for k, v in sorted(h.attrib.items()) if k not in ("name", "source", "formatTrigger")}
            if zona:
                props["zona"] = zona
            if tag == "text":
                props["texto"] = "".join(s.text or "" for s in h.iter("{*}string", "string")).strip()
            nodos.append(NodoLayout(
                tipo=_TIPO_LAYOUT.get(tag, "otro"), nombre=h.get("name").upper(),
                origen_datos=h.get("source", "").upper() or None,
                trigger_formato=lx.referencia(h.get("formatTrigger"), f"layout.{h.get('name').upper()}.trigger_formato", lx.ne),
                propiedades=props,
                hijos=_layout(lx, h),
            ))
    return nodos


def _reporte(lx: _Lector, raiz) -> Reporte:
    ne: list[NoExtraido] = _no_modelados(raiz, {"data", "layout", "programUnits"} | _IGNORADOS)
    data = next(iter(_hijos(raiz, "data")), raiz)
    ne += _no_modelados(data, {"userParameter", "systemParameter", "dataSource", "link", *_TIPO_COLUMNA})
    enlaces = [EnlaceDatos(
        **lx.base(l), grupo_padre=l.get("parentGroup", "").upper() or None,
        columna_padre=l.get("parentColumn", "").upper() or None, consulta_hija=l.get("childQuery", "").upper(),
        columna_hija=l.get("childColumn", "").upper() or None, condicion=l.get("condition"), clausula=l.get("sqlClause"),
    ) for l in _hijos(data, "link")]
    padre_de_consulta = {e.consulta_hija: e.grupo_padre for e in enlaces}
    consultas, grupos = [], []
    for ds in _hijos(data, "dataSource"):
        sel = next(iter(_hijos(ds, "select")), None)
        consultas.append(ConsultaReporte(**lx.base(ds), sql=None if sel is None else (sel.text or "").strip() or None))
        padre = padre_de_consulta.get(ds.get("name", "").upper())
        for g in _hijos(ds, "group"):
            grupos.append(GrupoReporte(**lx.base(g), consulta=ds.get("name", "").upper(), grupo_padre=padre,
                                       columnas=_columnas(lx, g)))
            padre = grupos[-1].nombre
    if columnas := _columnas(lx, data):
        # Columnas de nivel reporte (fuera de toda consulta): grupo sin consulta.
        grupos.append(GrupoReporte(**lx.base(data, "REPORTE"), columnas=columnas))
    parametros = [_parametro(lx, p) for p in _hijos(data, "userParameter", "systemParameter")]
    sistema = {p.nombre: p.valor_inicial for p in parametros if p.es_sistema and p.valor_inicial}
    salida = None
    if sistema:
        salida = SalidaReporte(formato=sistema.pop("DESFORMAT", None), destino=sistema.pop("DESTYPE", None), propiedades=sistema)
    triggers = []
    for attr, nombre in _TRIGGERS_REPORTE.items():
        if raiz.get(attr):
            tne: list[NoExtraido] = []
            codigo = lx.referencia(raiz.get(attr), "codigo", tne)
            triggers.append(Trigger(**lx.base(raiz, nombre), nivel="reporte", ambito="REPORTE", codigo=codigo, no_extraido=tne))
    layout = [n for l in _hijos(raiz, "layout") for n in _layout(lx, l)]
    # Al final: solo las unidades que no son trigger, fórmula ni validación.
    unidades = [UnidadPrograma(**lx.base(u), tipo=_TIPO_UNIDAD.get(_local(u), "desconocido"), codigo=lx.codigo(u))
                for n, u in lx.unidades.items() if n not in lx.usadas]
    nombre = raiz.get("name", "").upper()
    return Reporte(
        id=f"reporte:{nombre}", **lx.base(raiz), fuentes_usadas=["xml_reportes"],
        version_herramienta_oracle=raiz.get("DTDVersion"), titulo=raiz.get("title"),
        parametros=parametros, consultas=consultas, grupos=grupos, enlaces=enlaces, triggers=triggers,
        unidades_programa=unidades, layout=layout, salida=salida, no_extraido=ne + lx.ne,
    )


class ExtractorReportsXml:
    nombre = "reports_xml"
    version = "3"
    tipos_archivo = ("xml_reporte",)

    def extraer(self, ruta: Path, relativa: str, sha256: str) -> list[Artefacto]:
        raiz, errores, ne_codificacion = parsear_xml(ruta)
        if raiz is None or _local(raiz) != "report" or not raiz.get("name"):
            raise ValueError("no es un XML de rwconverter: se esperaba la raíz <report name=...>")
        rep = _reporte(_Lector(relativa, sha256, raiz), raiz)
        if ne_codificacion:
            rep.confianza = "media"
            rep.no_extraido += ne_codificacion
        if errores:
            rep.confianza = "media"
            rep.no_extraido.append(NoExtraido(campo="xml", razon="XML con errores; se recuperó lo legible: " + "; ".join(errores[:5])))
        if _U_FFFD in etree.tostring(raiz, encoding="unicode"):
            rep.confianza = "media"
            rep.no_extraido.append(NoExtraido(campo="xml", razon="el XML contiene U+FFFD: rwconverter perdió caracteres (NLS_LANG no UTF-8)"))
        return [rep]
