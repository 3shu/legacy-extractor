"""Extractor heurístico de binarios de Forms: .fmb, .mmb, .olb (almacén de objetos) y .pll (solo código).

Lee el formato con `ros.py` y arma un árbol con las mismas etiquetas y atributos que frmf2xml, para que
`forms_xml` lo convierta al modelo canónico sin duplicar reglas. Solo se llenan las propiedades de
PROPIEDADES; el binario guarda solo lo distinto del defecto (como frmf2xml), así que una propiedad
decodificada que falta toma el defecto de `forms_xml.DEFECTOS`.

Identificadores verificados (paso 7) comparando con el XML de frmf2xml: SONDA_FORM, SINT_FORM, SINT_MENU y
SINT_OLB (Forms 12.2.1.4) y las 6 muestras de AWS (10.1.2 y 12.2.1.4). Las enumeraciones salen sobre todo
de 12.2.1.4: ItemType cambia entre versiones (TIPO_ITEM_POR_VERSION); un código sin traducción deja el
atributo vacío y se registra en `no_extraido`. Archivos de otras versiones: confianza baja.

No se extraen: presentación (posición, tamaño, fuentes, colores), herencia de clases de propiedad y de
.olb, objetos de tipo no reconocido (se cuentan en `no_extraido`), librerías adjuntas de un .pll y .rdf
(formato distinto, sin muestras verificables; usar rwconverter).
"""

from __future__ import annotations

import re
from pathlib import Path

from lxml import etree

from ..model import Artefacto, Codigo, Libreria, NoExtraido, Origen, UnidadPrograma
from ..plsql.analyzer import analizar
from ..plsql.lexer import significativos
from ..plsql.unidades import TIPO_UNIDAD
from . import ros
from .forms_xml import _biblioteca, _formulario, _Lector, _menu, _rutinas

NS = "http://xmlns.oracle.com/Forms"
T, N, B = "texto", "numero", "bool"

TIPOS = {
    0x03: "Alert", 0x05: "AttachedLibrary", 0x07: "Block", 0x0B: "Canvas", 0x0D: "LOVColumnMapping",
    0x0F: "RecordGroupColumn", 0x11: "ObjectLibrary", 0x16: "FormModule", 0x18: "ModuleParameter",
    0x1A: "DataSourceColumn", 0x1E: "Item", 0x22: "ListItemElement", 0x24: "LOV", 0x26: "MenuModule",
    0x28: "Menu", 0x2A: "MenuItem", 0x34: "ObjectGroup", 0x36: "ObjectGroupChild", 0x3A: "ProgramUnit",
    0x3E: "RadioButton", 0x40: "RecordGroup", 0x42: "Relation", 0x44: "Trigger", 0x4A: "VisualAttribute",
    0x4E: "Window", 0x58: "TabPage", 0x62: "ObjectLibraryTab", 0x67: "Report", 0x7B: "RecordGroupColumnRow",
}
# Tipos de registro sin modelo propio que no se reportan: presentación y estructuras internas.
_IGNORADOS = {0x09, 0x13, 0x2C, 0x54, 0x56, 0x64}  # Graphics, roles, entrada de pestaña .olb, texto, fórmulas compiladas

_NOMBRE = {0xD3: ("Name", T)}
PROPIEDADES: dict[str, dict[int, tuple[str, object]]] = {
    "FormModule": {**_NOMBRE, 0x133: ("Title", T), 0x61: ("MenuModule", T), 0x3B: ("ConsoleWindow", T)},
    "Block": {
        **_NOMBRE, 0x20A: ("QueryDataSourceName", T), 0x209: ("DMLDataName", T), 0x167: ("WhereClause", T),
        0xF1: ("OrderByClause", T), 0x10C: ("RecordsDisplayCount", N), 0x210: ("DatabaseBlock", B),
        0x211: ("QueryDataSourceType", {1: "Table", 2: "Procedure", 4: "FROM clause query"}),
        0x86: ("InsertAllowed", B), 0x142: ("UpdateAllowed", B), 0x41: ("DeleteAllowed", B), 0x101: ("QueryAllowed", B),
        0xA0: ("LockMode", {0: "Immediate", 1: "Delayed"}), 0x212: ("QueryAllRecords", B),
    },
    "DataSourceColumn": {
        0x20B: ("DSCName", T), 0x20C: ("DSCType", {0: "VARCHAR2", 1: "NUMBER", 4: "DATE"}), 0x258: ("DSCLength", N),
        0x259: ("DSCMandatory", B), 0x25A: ("DSCPrecision", N), 0x25B: ("DSCScale", N),
    },
    "Item": {
        **_NOMBRE, 0x8D: ("DataType", {0: "Char", 1: "Number", 2: "Date", 4: "Integer", 5: "Datetime", 6: "Long"}),
        0xAF: ("MaximumLength", N), 0x11B: ("Required", B), 0x158: ("ColumnName", T), 0x14: ("DatabaseItem", B),
        0x2EF: ("InitializeValue", T), 0x6E: ("FormatMask", T), 0xA5: ("LovName", T), 0xA8: ("ValidateFromList", B),
        0x8C: ("CopyValueFromItem", T), 0x14B: ("CalculateMode", {0: "None", 1: "Formula", 2: "Summary"}),
        0x1DD: ("Formula", T), 0x1DE: ("SummaryFunction", {0: "None", 2: "Count"}), 0x2AD: ("SummaryBlockName", T),
        0x1DF: ("SummaryItemName", T), 0x21: ("CanvasName", T), 0x1F2: ("TabPageName", T), 0x18A: ("Prompt", T),
        0x97: ("Label", T), 0x2A: ("CheckedValue", T), 0x141: ("UncheckedValue", T), 0x56: ("Enabled", B),
        0xD5: ("KeyboardNavigable", B), 0xC7: ("MouseNavigate", B), 0xD2: ("MultiLine", B),
        0x3A7: ("DataLengthSemantics", {1: "BYTE"}),
    },
    "ListItemElement": {0x97: ("Name", T), 0x147: ("Value", T)},
    "RadioButton": {**_NOMBRE, 0x97: ("Label", T), 0x108: ("RadioButtonValue", T)},
    "Trigger": {**_NOMBRE, 0x57: ("ExecuteHierarchy", {0: "Override", 1: "Before", 2: "After"})},
    "ProgramUnit": {**_NOMBRE, 0x1D3: ("ProgramUnitType", {4: "Package Spec", 8: "Package Body", 32: "Function", 128: "Procedure"})},
    "Relation": {
        **_NOMBRE, 0x44: ("DetailBlock", T), 0x94: ("JoinCondition", T), 0x40: ("Deferred", B), 0x10: ("AutoQuery", B),
        0x42: ("DeleteRecord", {0: "Cascading", 1: "Isolated", 2: "Non Isolated"}),
    },
    "Canvas": {
        **_NOMBRE, 0x16F: ("WindowName", T),
        0x2D: ("CanvasType", {0: "Content", 1: "Stacked", 2: "Vertical Toolbar", 3: "Horizontal Toolbar", 4: "Tab"}),
    },
    "TabPage": {**_NOMBRE, 0x97: ("Label", T)},
    "Window": {**_NOMBRE, 0x133: ("Title", T), 0x171: ("WindowStyle", {0: "Document", 1: "Dialog"}), 0xC2: ("Modal", B)},
    "Alert": {
        **_NOMBRE, 0x133: ("Title", T), 0x0A: ("AlertMessage", T), 0x0B: ("AlertStyle", {0: "Stop", 1: "Caution", 2: "Note"}),
        0x06: ("Button1Label", T), 0x07: ("Button2Label", T), 0x08: ("Button3Label", T),
    },
    "ModuleParameter": {**_NOMBRE, 0x73: ("ParameterDataType", {0: "Char", 1: "Number", 2: "Date"}), 0x74: ("ParameterInitializeValue", T)},
    "LOV": {**_NOMBRE, 0x133: ("Title", T), 0x111: ("RecordGroupName", T)},
    "LOVColumnMapping": {**_NOMBRE, 0x133: ("Title", T), 0x11C: ("ReturnItem", T)},
    "RecordGroup": {**_NOMBRE, 0x114: ("RecordGroupType", {0: "Query", 1: "Static"}), 0x113: ("RecordGroupQuery", T)},
    "RecordGroupColumn": {**_NOMBRE, 0x2F: ("ColumnDataType", {0: "Character", 1: "Number"}), 0xAF: ("MaximumLength", N)},
    "RecordGroupColumnRow": {0x147: ("Value", T)},
    "AttachedLibrary": {**_NOMBRE, 0x9C: ("LibraryLocation", T)},
    "ObjectGroup": dict(_NOMBRE),
    "ObjectGroupChild": dict(_NOMBRE),
    "VisualAttribute": {**_NOMBRE, 0x13: ("BackColor", T), 0x6C: ("ForegroundColor", T)},
    "Report": {**_NOMBRE, 0x75: ("Filename", T), 0x1FD: ("DataSourceBlock", T)},
    "MenuModule": {**_NOMBRE, 0xAE: ("MainMenu", T), 0x146: ("UseSecurity", B)},
    "Menu": dict(_NOMBRE),
    "MenuItem": {
        **_NOMBRE, 0x97: ("Label", T), 0x38: ("CommandType", {0: "Null", 1: "Menu", 2: "PL/SQL"}),
        0xB8: ("MenuItemType", {0: "Plain", 3: "Separator"}), 0x2C0: ("SubMenuName", T),
    },
    "ObjectLibrary": dict(_NOMBRE),
    "ObjectLibraryTab": {**_NOMBRE, 0x97: ("Label", T)},
}
# ItemType (propiedad 0x8b) cambia entre versiones de Forms. Por versión mayor; solo lo verificado.
TIPO_ITEM_POR_VERSION = {
    12: {0: "Bean Area", 1: "Check Box", 2: "Display Item", 3: "Hierarchical Tree", 4: "Image", 5: "List Item",
         6: "Push Button", 7: "Radio Group", 8: "Text Item"},
    10: {7: "Push Button", 9: "Text Item"},
}
# Código por índice (propiedad 0x1d0) y referencias a la lista de roles (registro 0x13, un 0xd3 por rol).
_CODIGO = {"Trigger": "TriggerText", "ProgramUnit": "ProgramUnitText", "MenuItem": "MenuItemCode", "MenuModule": "StartupCode"}
_ROLES = {"MenuModule": (0xC5, "MenuModuleRole"), "MenuItem": (0x8A, "MenuItemRole")}
_CON_INDICE = {"ListItemElement", "RecordGroupColumnRow"}
# Juegos de caracteres de Oracle (id NLS) -> códec de Python. Vistos: 1, 560, 873; el resto, ids estándar de NLS.
CODECS = {1: "ascii", 31: "latin-1", 46: "iso8859-15", 170: "cp1250", 171: "cp1251", 178: "cp1252",
          560: "cp1256", 871: "utf-8", 873: "utf-8"}
VERSIONES_VERIFICADAS = (12,)
_NO_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


class _Lectura:
    """Árbol tipo frmf2xml construido desde el binario, con lo que no se pudo extraer."""

    def __init__(self, r: ros.Ros):
        self.r = r
        self.no_extraido: list[NoExtraido] = []
        self._pendientes: dict[tuple[str, str], list[str]] = {}  # (Etiqueta.campo, razón) -> objetos
        self.version = r.version
        mayor = (r.version or 0) // 10_000_000
        self.tipos_item = TIPO_ITEM_POR_VERSION.get(mayor, {})
        modulo = next((x for x in r.registros.values() if x.seq == 1), None)
        self.codec = CODECS.get(modulo.valor(0x2E3)) if modulo else None
        self.codigo = {c.indice: c for c in r.codigo if c.indice is not None}

    def texto(self, crudo: bytes | None, donde: str) -> str | None:
        if crudo is None:
            return None
        try:
            t = crudo.decode(self.codec or "ascii")
        except UnicodeDecodeError:
            self.anotar(donde, f"texto no decodificable con el juego de caracteres del módulo ({self.codec or 'desconocido'})")
            return None
        if _NO_XML.search(t):
            self.anotar(donde, "se quitaron caracteres de control del texto")
            t = _NO_XML.sub("", t)
        return t

    def arbol(self):
        r = self.r
        raiz = etree.Element(f"{{{NS}}}Module")
        if self.version:
            raiz.set("version", str(self.version))
        nodos: dict[int, etree._Element] = {}
        pestanas: dict[str, etree._Element] = {}
        desconocidos: dict[int, int] = {}
        huerfanos = 0
        for reg in sorted(r.registros.values(), key=lambda x: x.seq):
            tag = TIPOS.get(reg.tipo)
            if tag == "Trigger" and r.cadena(reg.valor(0xD3)) == b"FORMULA-CALCULATION":
                continue  # trigger interno que Forms genera para los ítems con fórmula; frmf2xml no lo muestra
            if tag is None:
                if reg.tipo not in _IGNORADOS and r.cadena(reg.valor(0xD3)):
                    desconocidos[reg.tipo] = desconocidos.get(reg.tipo, 0) + 1
                continue
            padre = raiz if reg.seq == 1 else nodos.get(reg.padre)
            entrada = r.registros.get(reg.padre)
            if entrada is not None and entrada.tipo == 0x2C:  # objeto de una pestaña de .olb
                padre = pestanas.get(self.texto(r.cadena(entrada.valor(0x2AE)), "ObjectLibraryTab:.Name") or "")
            if padre is None:
                huerfanos += 1
                continue
            nodo = etree.SubElement(padre, f"{{{NS}}}{tag}")
            nodos[reg.dir] = nodo
            self._atributos(reg, tag, nodo)
            if tag == "ObjectLibraryTab":
                pestanas[nodo.get("Name", "")] = nodo
        if desconocidos:
            detalle = ", ".join(f"0x{t:x} ({n})" for t, n in sorted(desconocidos.items()))
            self.no_extraido.append(NoExtraido(campo="objetos", razon=f"objetos del binario de tipo no reconocido: {detalle}"))
        if huerfanos:
            self.no_extraido.append(NoExtraido(campo="objetos", razon=f"{huerfanos} objetos sin padre reconocible en el binario"))
        for (campo, razon), objetos in self._pendientes.items():
            self.no_extraido.append(NoExtraido(campo=campo, razon=f"{razon}: {', '.join(objetos)}"))
        return raiz

    def anotar(self, donde: str, razon: str) -> None:
        """Lo no extraído se agrupa por Etiqueta.campo y razón, con la lista de objetos afectados."""
        etiqueta_objeto, campo = donde.rsplit(".", 1)
        etiqueta, _, objeto = etiqueta_objeto.partition(":")
        self._pendientes.setdefault((f"{etiqueta}.{campo}", razon), []).append(objeto)

    def _atributos(self, reg: ros.Registro, tag: str, nodo) -> None:
        r = self.r
        props = PROPIEDADES.get(tag, {})
        ruta = f"{tag}:{(r.cadena(reg.valor(0xD3)) or b'').decode('latin-1')}"
        for p, v in reg.props:
            if p == 0x8B and tag == "Item":
                nombre, conv = "ItemType", self.tipos_item
            elif p in props:
                nombre, conv = props[p]
            else:
                continue
            if conv == T:
                valor = self.texto(r.cadena(v), f"{ruta}.{nombre}") if r.es_puntero(v) else None
            elif conv == N:
                valor = str(v - (1 << 32) if v >= 1 << 31 else v)
            elif conv == B:
                valor = "true" if v else "false"
            else:
                valor = conv.get(v)
                if valor is None:
                    self.anotar(f"{ruta}.{nombre}", f"código {v} sin traducción verificada")
                    valor = ""
            if valor is not None:
                nodo.set(nombre, valor)
        if tag == "Item" and nodo.get("ItemType") == "List Item" and nodo.get("InitializeValue") is None:
            self.anotar(f"{ruta}.valor_inicial", "el valor inicial de los ítems de lista no se decodifica del binario")
        if tag == "Window" and nodo.get("Modal") is None and nodo.get("WindowStyle") == "Dialog":
            nodo.set("Modal", "true")  # verificado: el defecto de Modal depende del estilo
        if tag in _CON_INDICE:
            nodo.set("Index", str(len(nodo.getparent().findall(nodo.tag))))
        if tag in _CODIGO:
            indice = reg.valor(0x1D0)
            cod = self.codigo.get(indice)
            if cod is not None:
                texto = self.texto(cod.texto, f"{ruta}.codigo")
                if texto is not None:
                    nodo.set(_CODIGO[tag], texto)
            elif indice is not None:
                self.anotar(f"{ruta}.codigo", "no se encontró el registro de código en el binario")
        if tag in _ROLES:
            prop, hijo = _ROLES[tag]
            lista = r.registros.get(reg.valor(prop) or -1)
            for i, (_, v) in enumerate((x for x in (lista.props if lista else []) if x[0] == 0xD3), 1):
                rol = self.texto(r.cadena(v), f"{ruta}.roles")
                if rol is not None:
                    etree.SubElement(nodo, f"{{{NS}}}{hijo}", Index=str(i), Value=rol)


class _LectorBinario(_Lector):
    fuente = "binario"


_CONSTRUCTORES = {"FormModule": _formulario, "MenuModule": _menu, "ObjectLibrary": _biblioteca}
_NOTA = NoExtraido(
    campo="binario",
    razon="lectura heurística del binario (extractors/binario.py): solo propiedades decodificadas; no se extraen "
    "presentación, herencia de clases de propiedad ni de bibliotecas de objetos",
)


def _confianza(version: int | None) -> str:
    return "media" if version and version // 10_000_000 in VERSIONES_VERIFICADAS else "baja"


def _libreria(r: ros.Ros, relativa: str, sha256: str) -> Libreria:
    """.pll: solo las unidades de programa (no tiene almacén de objetos)."""
    nombre = Path(relativa).stem.upper()
    origen = Origen(fuente="binario", archivo=relativa, sha256=sha256)
    ne = [_NOTA, NoExtraido(campo="librerias_adjuntas", razon="no se extraen del .pll binario; convertir a .pld con convertir.py")]
    unidades, textos = [], []
    for c in r.codigo:
        try:
            texto = c.texto.decode("utf-8")
        except UnicodeDecodeError:
            texto = c.texto.decode("cp1252", errors="replace")
            ne.append(NoExtraido(campo="codificacion", razon=f"{c.nombre!r} no es UTF-8; se leyó como WE8MSWIN1252 (SUPUESTO)"))
        textos.append((c.nombre.decode("latin-1").upper(), texto))
    locales = frozenset(n for n, _ in textos)
    for n, texto in textos:
        ts = significativos(texto)
        palabra = ts[0].texto.upper() if ts else ""
        tipo = TIPO_UNIDAD.get(palabra, "desconocido")
        if palabra == "PACKAGE" and len(ts) > 1 and ts[1].texto.upper() == "BODY":
            tipo = "paquete_cuerpo"
        unidades.append(UnidadPrograma(
            nombre=n, origen=origen, confianza="media", tipo=tipo,
            codigo=Codigo(texto=texto, lineas=texto.count("\n") + 1, hallazgos=analizar(texto, locales)),
        ))
    if not unidades:
        raise ValueError("el .pll no contiene registros de código legibles")
    return Libreria(
        id=f"libreria:{nombre}", nombre=nombre, origen=origen, confianza="media", fuentes_usadas=["binario"],
        unidades_programa=sorted(unidades, key=lambda u: u.nombre), no_extraido=ne,
    )


class ExtractorBinario:
    nombre = "binario"
    version = "1"
    tipos_archivo = ("fmb", "mmb", "olb", "pll")

    def extraer(self, ruta: Path, relativa: str, sha256: str) -> list[Artefacto]:
        r = ros.leer(ruta.read_bytes())
        if ruta.suffix.lower() == ".pll":
            art = _libreria(r, relativa, sha256)
        else:
            lec = _Lectura(r)
            raiz = lec.arbol()
            modulo = next((h for h in raiz if etree.QName(h).localname in _CONSTRUCTORES), None)
            if modulo is None or not modulo.get("Name"):
                raise ValueError("no se encontró el almacén de objetos del módulo en el binario")
            lx = _LectorBinario(relativa, sha256, _rutinas(modulo))
            lx.confianza = _confianza(r.version)
            art = _CONSTRUCTORES[etree.QName(modulo).localname](lx, modulo, raiz.get("version"))
            art.no_extraido = [_NOTA, *art.no_extraido, *lec.no_extraido]
            if lx.confianza == "baja":
                art.no_extraido.append(NoExtraido(
                    campo="version", razon="versión de Forms sin enumeraciones verificadas (solo 12.2.1.4): confianza baja"))
        art.no_extraido += [NoExtraido(campo="binario", razon=a) for a in r.avisos]
        return [art]
