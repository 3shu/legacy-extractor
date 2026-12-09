"""Extractor de los XML de frmf2xml: FormModule (.fmb), MenuModule (.mmb), ObjectLibrary (.olb).

Formato verificado con Forms 12.2.1.4 (context.md §5) y con el esquema que genera
`frmxmlsg.sh` (forms.xsd):
- Todos los elementos en el namespace de Forms; los valores enumerados van como texto
  ("Text Item", "PL/SQL", ...).
- El código va en atributos (TriggerText, ProgramUnitText, MenuItemCode, StartupCode) con
  los saltos de línea doblemente escapados: tras parsear queda el literal `&#10;`.
- Con la opción por defecto (DUMP=OVERRIDDEN) solo se escriben las propiedades distintas
  del valor por defecto. DEFECTOS reproduce esos valores; cada uno se verificó con
  `frmf2xml DUMP=ALL` en la VM (2026-11-26). Los XML generados con DUMP=ALL también se
  aceptan: sus atributos llevan prefijo de namespace y se leen por nombre local.

Lo que no se modela se declara en `no_extraido` del artefacto (nunca se descarta en silencio).
"""

from __future__ import annotations

import re
from pathlib import Path

from lxml import etree

from ..model import (
    Alerta,
    Artefacto,
    AtributoVisual,
    BibliotecaObjetos,
    Bloque,
    Calculo,
    Canvas,
    Codigo,
    ColumnaFuente,
    ColumnaGrupo,
    ElementoLista,
    Formulario,
    FuenteDatos,
    GrupoRegistros,
    Herencia,
    Item,
    ItemMenu,
    Lov,
    MapeoLov,
    Menu,
    NoExtraido,
    ObjetoReporte,
    Origen,
    Parametro,
    Relacion,
    SubMenu,
    Trigger,
    UnidadPrograma,
    Ventana,
)
from ..plsql.analyzer import analizar

# Valores por defecto de las propiedades que frmf2xml omite. Verificados con DUMP=ALL
# (Forms 12.2.1.4). DMLDataName no está aquí: su defecto es QueryDataSourceName.
DEFECTOS: dict[str, dict[str, str]] = {
    "Block": {
        "DatabaseBlock": "true", "QueryDataSourceType": "Table", "QueryDataSourceName": "",
        "InsertAllowed": "true", "UpdateAllowed": "true", "DeleteAllowed": "true",
        "QueryAllowed": "true", "RecordsDisplayCount": "1", "LockMode": "Automatic", "WhereClause": "",
    },
    "Item": {
        "ItemType": "Text Item", "DataType": "Char", "DatabaseItem": "true", "Required": "false",
        "MaximumLength": "30", "ValidateFromList": "false", "CalculateMode": "None",
    },
    "Trigger": {"ExecuteHierarchy": "Override"},
    "Alert": {"AlertStyle": "Stop", "Button1Label": "OK", "Button2Label": "Cancel", "Button3Label": ""},
    "Window": {"WindowStyle": "Document", "Modal": "false"},
    "Canvas": {"CanvasType": "Content"},
    "Relation": {"Deferred": "false", "AutoQuery": "true", "DeleteRecord": "Non Isolated"},
    "ModuleParameter": {"ParameterDataType": "Char", "ParameterInitializeValue": ""},
    "RecordGroup": {"RecordGroupType": "Query"},
    "MenuItem": {"CommandType": "PL/SQL", "MenuItemType": "Plain"},
    "MenuModule": {"UseSecurity": "false"},
}

TIPO_ITEM = {
    "Text Item": "texto", "Display Item": "display", "List Item": "lista", "Check Box": "checkbox",
    "Push Button": "boton", "Radio Group": "radio", "Image": "imagen", "Bean Area": "bean",
    "Chart Item (Obsolete)": "chart", "OLE Container (Obsolete)": "ole",
    "ActiveX Control (Obsolete)": "ole", "VBX Control (Obsolete)": "ole",
    "Hierarchical Tree": "otro", "User Area": "otro", "Sound (Obsolete)": "otro",
}
TIPO_CANVAS = {
    "Content": "contenido", "Stacked": "apilado", "Tab": "pestanas",
    "Vertical Toolbar": "barra_herramientas", "Horizontal Toolbar": "barra_herramientas",
}
TIPO_FUENTE = {"Table": "tabla", "Procedure": "procedimiento", "FROM clause query": "from_query", "None": "ninguna"}
TIPO_UNIDAD = {
    "Procedure": "procedimiento", "Function": "funcion", "Package Spec": "paquete_especificacion",
    "Package Body": "paquete_cuerpo", "Type": "tipo",
}
TIPO_COMANDO = {"PL/SQL": "plsql", "Menu": "menu", "Null": "nulo"}
BORRADO = {"Cascading": "cascading", "Isolated": "isolated", "Non Isolated": "non_isolated"}

# Atributos de presentación que no van a `propiedades` (context.md §6).
_DECORATIVOS = re.compile(
    r"^(Name|DirtyInfo|PersistentClientInfoLength|[XY]Position|Width|Height|DistanceBetweenRecords"
    r"|ItemsDisplay|.*Font.*|.*Color|.*FillPattern|Bevel|Prompt.+|.*Scrollbar.*|Viewport.*"
    r"|(Edit|Lov)[XY]Position|ListElementCount|RoleCount|ObjectCount|ColumnValuesCount"
    r"|LanguageDirection|.*ReadingOrder|.*Justification|VisualAttributeName|Coordinate.*)$"
)
_U_FFFD = "�"
_ENTIDAD = re.compile(r"&#(x[0-9a-fA-F]+|\d+);")
_RAZON_FFFD = (
    "el XML contiene U+FFFD: frmf2xml perdió caracteres (NLS_LANG/locale no UTF-8 al convertir); "
    "volver a convertir con convertir.py"
)
_RAZON_CP1252 = (
    "el XML no es válido en la codificación que declara; se leyó como WE8MSWIN1252 (SUPUESTO). "
    "Volver a convertir con convertir.py (NLS_LANG=...AL32UTF8)"
)


def parsear_xml(ruta: Path) -> tuple[etree._Element | None, list[str], list[NoExtraido]]:
    """Parsea con lxml seguro (sin entidades ni red) y tolerante.

    Devuelve (raíz, errores recuperados, no_extraido de codificación). Si los bytes no
    corresponden a la codificación declarada (p. ej. cp1252 declarado UTF-8), se vuelve a
    leer como cp1252 en vez de quedarse con la recuperación de lxml, que deforma los acentos.
    """
    def _parse(**extra):
        parser = etree.XMLParser(resolve_entities=False, no_network=True, recover=True, huge_tree=True, **extra)
        raiz = etree.parse(str(ruta), parser).getroot()
        return raiz, parser.error_log

    raiz, log = _parse()
    if any(e.type_name == "ERR_INVALID_ENCODING" for e in log):
        raiz2, log2 = _parse(encoding="cp1252")
        if raiz2 is not None and not len(log2):
            return raiz2, [], [NoExtraido(campo="codificacion", razon=_RAZON_CP1252)]
    return raiz, [f"línea {e.line}: {e.message}" for e in log], []


# Hijos que se ignoran a propósito: solo presentación.
_HIJOS_IGNORADOS = {"Coordinate", "Graphics", "CompoundText", "TextSegment", "Font", "Point", "VisualState"}


def decodificar(texto: str) -> str:
    """Deshace el doble escape de frmf2xml: el literal `&#10;` vuelve a ser un salto de línea.

    ponytail: un `&#10;` escrito a propósito dentro de una cadena PL/SQL también se convierte;
    frmf2xml no los distingue (techo aceptado).
    """
    return _ENTIDAD.sub(lambda m: chr(int(m[1][1:], 16) if m[1][0] == "x" else int(m[1])), texto)


def version_legible(v: str | None) -> str | None:
    """'122010400' -> '12.2.1.4.0'.

    SUPUESTO: 11g y 14c usan el mismo patrón de 9 dígitos (solo verificado con 12.2.1.4);
    cualquier otro formato se devuelve tal cual.
    """
    if v and re.fullmatch(r"\d{9}", v):
        return ".".join(str(int(p)) for p in (v[:2], v[2], v[3:5], v[5:7], v[7:]))
    return v


def _local(nodo) -> str:
    return etree.QName(nodo).localname


def _attrs(nodo) -> dict[str, str]:
    """Atributos por nombre local (funciona con DUMP=OVERRIDDEN y DUMP=ALL)."""
    return {etree.QName(k).localname: v for k, v in nodo.attrib.items()}


def _hijos(nodo, *tags: str) -> list:
    return [h for h in nodo if isinstance(h.tag, str) and _local(h) in tags]


def _bool(v: str | None) -> bool | None:
    return None if v is None else v.lower() == "true"


def _int(v: str | None) -> int | None:
    try:
        return int(v) if v not in (None, "") else None
    except ValueError:
        return None


class _Lector:
    """Estado de la lectura de un archivo: origen, unidades locales y avisos.

    También lo usa el extractor de binarios (fuente y confianza propias); ahí un valor enumerado sin
    traducción llega como "" y se trata como desconocido (None).
    """

    fuente = "xml_oficial"
    confianza = "alta"

    def __init__(self, relativa: str, sha256: str, rutinas_locales: frozenset[str]):
        self.relativa = relativa
        self.sha256 = sha256
        self.locales = rutinas_locales

    def origen(self, nodo) -> Origen:
        return Origen(fuente=self.fuente, archivo=self.relativa, sha256=self.sha256, linea=nodo.sourceline)

    def base(self, nodo, nombre: str | None = None) -> dict:
        return {"nombre": nombre if nombre is not None else _attrs(nodo).get("Name", ""), "origen": self.origen(nodo), "confianza": self.confianza}

    def valores(self, nodo, defectos: str | None = None) -> dict[str, str]:
        a = dict(DEFECTOS.get(defectos or _local(nodo), {}))
        a.update(_attrs(nodo))
        return a

    @staticmethod
    def texto(a: dict, clave: str, no_extraido: list[NoExtraido], campo: str) -> str | None:
        """Valor de texto; "" -> None; con U+FFFD -> None + no_extraido."""
        v = a.get(clave)
        if v and _U_FFFD in v:
            no_extraido.append(NoExtraido(campo=campo, razon=_RAZON_FFFD))
            return None
        return v or None

    def codigo(self, nodo, clave: str, no_extraido: list[NoExtraido]) -> Codigo | None:
        crudo = _attrs(nodo).get(clave)
        if crudo is None:
            return None
        texto = decodificar(crudo)
        if _U_FFFD in texto:
            # El código se conserva (es lo único disponible) pero se marca como incompleto.
            no_extraido.append(NoExtraido(campo="codigo", razon=_RAZON_FFFD + "; el texto del código está incompleto"))
        return Codigo(
            texto=texto,
            lineas=texto.count("\n") + 1,
            linea_inicio_archivo=nodo.sourceline,
            hallazgos=analizar(texto, self.locales),
        )

    @staticmethod
    def propiedades(a: dict[str, str], usados: set[str]) -> dict[str, str]:
        return {k: v for k, v in sorted(a.items()) if k not in usados and not _DECORATIVOS.match(k)}

    # ------------------------------------------------------------------ comunes
    def trigger(self, nodo, nivel: str, ambito: str) -> Trigger:
        a = self.valores(nodo)
        ne: list[NoExtraido] = []
        return Trigger(
            **self.base(nodo),
            nivel=nivel,
            ambito=ambito,
            ejecucion=a["ExecuteHierarchy"].lower() if a["ExecuteHierarchy"] in ("Override", "Before", "After") else None,
            codigo=self.codigo(nodo, "TriggerText", ne),
            hereda_de=_herencia(nodo),
            no_extraido=ne,
        )

    def unidad(self, nodo) -> UnidadPrograma:
        a = _attrs(nodo)
        ne: list[NoExtraido] = []
        tipo = TIPO_UNIDAD.get(a.get("ProgramUnitType", ""), "desconocido")
        return UnidadPrograma(
            **self.base(nodo), tipo=tipo, codigo=self.codigo(nodo, "ProgramUnitText", ne), hereda_de=_herencia(nodo), no_extraido=ne
        )

    @staticmethod
    def librerias(nodo) -> list[str]:
        """Nombres de las librerías adjuntas (AttachedLibrary/@Name, en mayúsculas)."""
        return [_attrs(h).get("Name", "").upper() for h in _hijos(nodo, "AttachedLibrary")]


def _herencia(nodo) -> Herencia | None:
    """Referencia al objeto padre si `nodo` está subclasificado.

    Verificado con XML de frmf2xml (Forms 12.2.1.4, módulos 10g): el objeto subclasificado lleva
    ParentModule/ParentName/ParentFilename; sus hijos heredados no los repiten y llevan
    SubclassSubObject="true" (p. ej. Block con ParentModule > Item SubclassSubObject > Trigger
    SubclassSubObject). Lo que no se sobrescribe (p. ej. TriggerText) no se vuelca: vive en el padre.
    """
    ruta: list[str] = []
    n = nodo
    while n is not None and isinstance(n.tag, str):
        a = _attrs(n)
        if a.get("ParentModule"):
            return Herencia(
                modulo=a["ParentModule"].upper(),
                objeto=".".join([a.get("ParentName") or a.get("Name", ""), *reversed(ruta)]),
                archivo=a.get("ParentFilename") or None,
            )
        if a.get("SubclassSubObject") != "true":
            return None
        ruta.append(a.get("Name", ""))
        n = n.getparent()
    return None


def _objetos_ausentes(nodo) -> list[NoExtraido]:
    """Hijos de grupos de objetos sin objeto real en el módulo.

    frmf2xml avisa "Object group child X has no real object" cuando el objeto venía de un módulo
    o .olb que no estaba disponible al guardar o convertir: el XML no lo trae y el módulo queda incompleto.
    """
    presentes = {_attrs(h).get("Name", "").upper() for h in nodo if isinstance(h.tag, str) and _local(h) != "ObjectGroup"}
    salida = []
    for g in _hijos(nodo, "ObjectGroup"):
        ga = _attrs(g)
        faltan = sorted({n for h in _hijos(g, "ObjectGroupChild") if (n := _attrs(h).get("Name", "").upper()) not in presentes})
        if faltan:
            padre = f" (heredado de {ga['ParentModule'].upper()})" if ga.get("ParentModule") else ""
            salida.append(NoExtraido(
                campo="grupos_objetos",
                razon=f"el grupo de objetos {ga.get('Name', '')}{padre} nombra {len(faltan)} objeto(s) que no están en el módulo "
                f"(su fuente no estaba disponible al convertir): {', '.join(faltan)}",
            ))
    return salida


def _rutinas(nodo) -> frozenset[str]:
    """Nombres de las unidades de programa del módulo (para distinguir llamadas locales)."""
    return frozenset(
        _attrs(p).get("Name", "").upper() for p in nodo.iter() if isinstance(p.tag, str) and _local(p) == "ProgramUnit"
    )


def _no_modelados(nodo, modelados: set[str]) -> list[NoExtraido]:
    conteo: dict[str, int] = {}
    for h in nodo:
        if isinstance(h.tag, str) and (t := _local(h)) not in modelados and t not in _HIJOS_IGNORADOS:
            conteo[t] = conteo.get(t, 0) + 1
    if not conteo:
        return []
    detalle = ", ".join(f"{k} ({v})" for k, v in sorted(conteo.items()))
    return [NoExtraido(campo="elementos", razon=f"elementos del XML aún no modelados: {detalle}")]


# ---------------------------------------------------------------------------- formularios


def _item(lx: _Lector, nodo, bloque: str, es_control: bool) -> Item:
    a = lx.valores(nodo)
    ne: list[NoExtraido] = []
    nombre = a.get("Name", "")
    tipo = TIPO_ITEM.get(a["ItemType"], "desconocido")
    # DatabaseItem vale "true" por defecto incluso en botones y en bloques de control
    # (verificado con DUMP=ALL): solo indica algo en ítems de un bloque de base de datos.
    es_bd = False if tipo == "boton" or es_control else _bool(a["DatabaseItem"])
    elementos = [
        ElementoLista(etiqueta=_Lector.texto(_attrs(e), "Name", ne, "elementos_lista") or "", valor=_attrs(e).get("Value"))
        for e in sorted(_hijos(nodo, "ListItemElement"), key=lambda e: _int(_attrs(e).get("Index")) or 0)
    ] + [
        ElementoLista(etiqueta=_Lector.texto(_attrs(r), "Label", ne, "elementos_lista") or _attrs(r).get("Name", ""), valor=_attrs(r).get("RadioButtonValue"))
        for r in _hijos(nodo, "RadioButton")
    ]
    calculo = None
    if a["CalculateMode"] == "Formula":
        calculo = Calculo(modo="formula", expresion=a.get("Formula"))
    elif a["CalculateMode"] == "Summary":
        calculo = Calculo(
            modo="resumen",
            funcion_resumen=a.get("SummaryFunction"),
            bloque_resumido=a.get("SummaryBlockName") or None,
            item_resumido=a.get("SummaryItemName") or None,
        )
    usados = {
        "ItemType", "ColumnName", "DatabaseItem", "DataType", "MaximumLength", "Required", "InitializeValue",
        "FormatMask", "LovName", "ValidateFromList", "CopyValueFromItem", "CalculateMode", "Formula",
        "SummaryFunction", "SummaryBlockName", "SummaryItemName", "CanvasName", "TabPageName", "Prompt", "Label",
    }
    sin_dato = tipo == "boton"
    return Item(
        **lx.base(nodo),
        tipo=tipo,
        columna=a.get("ColumnName") or None,
        es_base_datos=es_bd,
        tipo_dato=None if sin_dato else a["DataType"] or None,
        longitud=None if sin_dato else _int(a["MaximumLength"]),
        obligatorio=_bool(a["Required"]),
        valor_inicial=a.get("InitializeValue") or None,
        mascara_formato=a.get("FormatMask") or None,
        lov=a.get("LovName") or None,
        valida_desde_lista=_bool(a["ValidateFromList"]),
        elementos_lista=elementos,
        copia_valor_de=a.get("CopyValueFromItem") or None,
        calculo=calculo,
        canvas=a.get("CanvasName") or None,
        pestana=a.get("TabPageName") or None,
        etiqueta=lx.texto(a, "Prompt", ne, "etiqueta") or lx.texto(a, "Label", ne, "etiqueta"),
        propiedades=lx.propiedades(_attrs(nodo), usados),
        triggers=[lx.trigger(t, "item", f"{bloque}.{nombre}") for t in _hijos(nodo, "Trigger")],
        no_extraido=ne,
    )


def _bloque(lx: _Lector, nodo) -> tuple[Bloque, list[Relacion]]:
    a = lx.valores(nodo)
    ne: list[NoExtraido] = []
    nombre = a.get("Name", "")
    es_bd = _bool(a["DatabaseBlock"])
    tipo_fuente = TIPO_FUENTE.get(a["QueryDataSourceType"], "desconocido") if es_bd else "ninguna"
    fuente_nombre = a["QueryDataSourceName"] or None
    fuente = FuenteDatos(tipo=tipo_fuente)
    if tipo_fuente == "from_query":
        fuente = FuenteDatos(tipo=tipo_fuente, texto=fuente_nombre)
    elif tipo_fuente != "ninguna":
        fuente = FuenteDatos(tipo=tipo_fuente, nombre=fuente_nombre)
        if fuente_nombre is None:
            ne.append(NoExtraido(
                campo="fuente_datos.nombre",
                razon="bloque de base de datos sin QueryDataSourceName (SUPUESTO: Forms usaría el nombre del bloque)",
            ))
    # El defecto de DMLDataName es QueryDataSourceName (DUMP=ALL lo escribe explícito); solo
    # tiene sentido como destino DML cuando la fuente es una tabla.
    dml = a.get("DMLDataName") or None
    if dml is None or dml == fuente_nombre:
        dml = fuente_nombre if tipo_fuente == "tabla" else None
    columnas = [
        ColumnaFuente(
            nombre=c.get("DSCName", ""),
            tipo_dato=c.get("DSCType") or None,
            obligatorio=_bool(c.get("DSCMandatory")),
            longitud=_int(c.get("DSCLength")) or None,  # 0 = no aplica (NUMBER, DATE)
            precision=_int(c.get("DSCPrecision")) or None,
            escala=_int(c.get("DSCScale")) if (_int(c.get("DSCPrecision")) or 0) > 0 else None,  # -127 = sin escala
        )
        for c in map(_attrs, _hijos(nodo, "DataSourceColumn"))
        if c.get("Type", "Query") == "Query"
    ]
    relaciones = []
    for r in _hijos(nodo, "Relation"):
        ra = lx.valores(r)
        relaciones.append(Relacion(
            **lx.base(r),
            bloque_maestro=nombre,
            bloque_detalle=ra.get("DetailBlock", ""),
            condicion=ra.get("JoinCondition") or None,
            borrado=BORRADO.get(ra["DeleteRecord"]),
            coordinacion_diferida=_bool(ra["Deferred"]),
            coordinacion_automatica=_bool(ra["AutoQuery"]),
        ))
    usados = {
        "DatabaseBlock", "QueryDataSourceType", "QueryDataSourceName", "DMLDataName", "WhereClause", "OrderByClause",
        "QueryAllowed", "InsertAllowed", "UpdateAllowed", "DeleteAllowed", "RecordsDisplayCount", "LockMode",
    }
    bloque = Bloque(
        **lx.base(nodo),
        es_control=not es_bd,
        fuente_datos=fuente,
        dml_target=dml,
        where_defecto=a["WhereClause"] or None,
        order_by_defecto=a.get("OrderByClause") or None,
        permite_consulta=_bool(a["QueryAllowed"]),
        permite_insercion=_bool(a["InsertAllowed"]),
        permite_actualizacion=_bool(a["UpdateAllowed"]),
        permite_borrado=_bool(a["DeleteAllowed"]),
        registros_visibles=_int(a["RecordsDisplayCount"]),
        columnas_fuente=columnas,
        modo_bloqueo=a["LockMode"] or None,
        propiedades=lx.propiedades(_attrs(nodo), usados),
        items=[_item(lx, i, nombre, not es_bd) for i in _hijos(nodo, "Item")],
        triggers=[lx.trigger(t, "bloque", nombre) for t in _hijos(nodo, "Trigger")],
        no_extraido=ne,
    )
    return bloque, relaciones


def _formulario(lx: _Lector, nodo, version: str | None) -> Formulario:
    a = _attrs(nodo)
    ne: list[NoExtraido] = []
    nombre = a.get("Name", "")
    bloques, relaciones = [], []
    for b in _hijos(nodo, "Block"):
        bloque, rels = _bloque(lx, b)
        bloques.append(bloque)
        relaciones += rels
    canvas = []
    for c in _hijos(nodo, "Canvas"):
        ca = lx.valores(c)
        cnom = ca.get("Name", "")
        canvas.append(Canvas(
            **lx.base(c),
            tipo=TIPO_CANVAS.get(ca["CanvasType"], "desconocido"),
            ventana=ca.get("WindowName") or None,
            pestanas=[_attrs(t).get("Name", "") for t in _hijos(c, "TabPage")],
            items=[f"{b.nombre}.{i.nombre}" for b in bloques for i in b.items if i.canvas == cnom],
        ))
    ventanas = []
    for w in _hijos(nodo, "Window"):
        wa = lx.valores(w)
        wne: list[NoExtraido] = []
        ventanas.append(Ventana(
            **lx.base(w), titulo=lx.texto(wa, "Title", wne, "titulo"), tipo=wa["WindowStyle"].lower() or None,
            modal=_bool(wa["Modal"]), no_extraido=wne,
        ))
    alertas = []
    for al in _hijos(nodo, "Alert"):
        aa = lx.valores(al)
        ane: list[NoExtraido] = []
        botones = [lx.texto(aa, f"Button{n}Label", ane, "botones") for n in (1, 2, 3)]
        alertas.append(Alerta(
            **lx.base(al),
            titulo=lx.texto(aa, "Title", ane, "titulo"),
            mensaje=lx.texto(aa, "AlertMessage", ane, "mensaje"),
            estilo=aa["AlertStyle"] or None,
            botones=[b for b in botones if b],
            no_extraido=ane,
        ))
    parametros = []
    for p in _hijos(nodo, "ModuleParameter"):
        pa = lx.valores(p)
        parametros.append(Parametro(**lx.base(p), tipo_dato=pa["ParameterDataType"] or None, valor_inicial=pa["ParameterInitializeValue"] or None))
    lovs = []
    for lv in _hijos(nodo, "LOV"):
        la = _attrs(lv)
        lne: list[NoExtraido] = []
        lovs.append(Lov(
            **lx.base(lv),
            grupo_registros=la.get("RecordGroupName") or None,
            titulo=lx.texto(la, "Title", lne, "titulo"),
            columnas=[MapeoLov(columna=m.get("Name", ""), item_retorno=m.get("ReturnItem") or None) for m in map(_attrs, _hijos(lv, "LOVColumnMapping"))],
            no_extraido=lne,
        ))
    grupos = []
    for g in _hijos(nodo, "RecordGroup"):
        ga = lx.valores(g)
        grupos.append(GrupoRegistros(
            **lx.base(g),
            tipo={"Query": "consulta", "Static": "estatico"}.get(ga["RecordGroupType"], "desconocido"),
            consulta=ga.get("RecordGroupQuery") or None,
            columnas=[
                ColumnaGrupo(
                    nombre=_attrs(c).get("Name", ""),
                    tipo_dato=_attrs(c).get("ColumnDataType") or None,
                    valores=[_attrs(f).get("Value", "") for f in sorted(_hijos(c, "RecordGroupColumnRow"), key=lambda f: _int(_attrs(f).get("Index")) or 0)],
                )
                for c in _hijos(g, "RecordGroupColumn")
            ],
        ))
    modelados = {
        "Block", "Canvas", "Window", "Alert", "ModuleParameter", "LOV", "RecordGroup", "ProgramUnit", "Trigger",
        "AttachedLibrary", "ObjectGroup", "VisualAttribute", "Report",
    }
    ne += _no_modelados(nodo, modelados)
    ausentes = _objetos_ausentes(nodo)
    ne += ausentes
    if version:
        a = {**a, "version_modulo": version}
    form = Formulario(
        id=f"formulario:{nombre.upper()}",
        **lx.base(nodo),
        fuentes_usadas=[lx.fuente],
        version_herramienta_oracle=version_legible(version),
        titulo=lx.texto(a, "Title", ne, "titulo"),
        modulo_menu=a.get("MenuModule") or None,
        parametros=parametros,
        librerias_adjuntas=_Lector.librerias(nodo),
        grupos_objetos=[_attrs(o).get("Name", "") for o in _hijos(nodo, "ObjectGroup")],
        propiedades=lx.propiedades(a, {"Title", "MenuModule"}),
        ventanas=ventanas,
        canvas=canvas,
        bloques=bloques,
        relaciones=relaciones,
        lovs=lovs,
        grupos_registros=grupos,
        triggers=[lx.trigger(t, "formulario", nombre) for t in _hijos(nodo, "Trigger")],
        unidades_programa=[lx.unidad(u) for u in _hijos(nodo, "ProgramUnit")],
        alertas=alertas,
        atributos_visuales=[
            AtributoVisual(**lx.base(v), propiedades={k: x for k, x in sorted(_attrs(v).items()) if k not in ("Name", "DirtyInfo")})
            for v in _hijos(nodo, "VisualAttribute")
        ],
        objetos_reporte=[
            ObjetoReporte(**lx.base(r), archivo=_attrs(r).get("Filename") or None, bloque_datos=_attrs(r).get("DataSourceBlock") or None)
            for r in _hijos(nodo, "Report")
        ],
        no_extraido=ne,
    )
    if ausentes and form.confianza == "alta":
        form.confianza = "media"  # le faltan objetos: no está completo
    return form


# ---------------------------------------------------------------------------- menús


def _menu(lx: _Lector, nodo, version: str | None) -> Menu:
    a = lx.valores(nodo)
    ne: list[NoExtraido] = []
    nombre = a.get("Name", "")
    submenus = []
    for m in _hijos(nodo, "Menu"):
        items = []
        for mi in _hijos(m, "MenuItem"):
            ia = lx.valores(mi)
            ine: list[NoExtraido] = []
            codigo = lx.codigo(mi, "MenuItemCode", ine)
            llamados = [] if codigo is None else [
                h.valor for h in codigo.hallazgos if h.simbolo in ("CALL_FORM", "OPEN_FORM", "NEW_FORM") and h.valor
            ]
            items.append(ItemMenu(
                **lx.base(mi),
                etiqueta=lx.texto(ia, "Label", ine, "etiqueta"),
                tipo_comando="nulo" if ia["MenuItemType"] == "Separator"
                else TIPO_COMANDO.get(ia["CommandType"], "otro") if ia["CommandType"] else "desconocido",
                codigo=codigo,
                submenu=ia.get("SubMenuName") or None,
                roles=[_attrs(r).get("Value", "") for r in sorted(_hijos(mi, "MenuItemRole"), key=lambda r: _int(_attrs(r).get("Index")) or 0)],
                formularios_llamados=sorted(set(llamados)),
                no_extraido=ine,
            ))
        submenus.append(SubMenu(**lx.base(m), items=items))
    ne += _no_modelados(nodo, {"Menu", "MenuModuleRole", "AttachedLibrary", "ProgramUnit"})
    return Menu(
        id=f"menu:{nombre.upper()}",
        **lx.base(nodo),
        fuentes_usadas=[lx.fuente],
        version_herramienta_oracle=version_legible(version),
        menu_principal=a.get("MainMenu") or None,
        menus=submenus,
        roles=[_attrs(r).get("Value", "") for r in sorted(_hijos(nodo, "MenuModuleRole"), key=lambda r: _int(_attrs(r).get("Index")) or 0)],
        usa_seguridad=_bool(a["UseSecurity"]),
        codigo_inicio=lx.codigo(nodo, "StartupCode", ne),
        librerias_adjuntas=_Lector.librerias(nodo),
        unidades_programa=[lx.unidad(u) for u in _hijos(nodo, "ProgramUnit")],
        no_extraido=ne,
    )


# ---------------------------------------------------------------------------- bibliotecas de objetos


def _biblioteca(lx: _Lector, nodo, version: str | None) -> BibliotecaObjetos:
    nombre = _attrs(nodo).get("Name", "")
    pestanas, objetos, unidades = [], [], []
    for tab in _hijos(nodo, "ObjectLibraryTab"):
        pestanas.append(_attrs(tab).get("Name", ""))
        for obj in tab:
            if not isinstance(obj.tag, str):
                continue
            objetos.append(f"{_local(obj)}:{_attrs(obj).get('Name', '')}")
            if _local(obj) == "ProgramUnit":
                unidades.append(lx.unidad(obj))
    return BibliotecaObjetos(
        id=f"biblioteca_objetos:{nombre.upper()}",
        **lx.base(nodo),
        fuentes_usadas=[lx.fuente],
        version_herramienta_oracle=version_legible(version),
        pestanas=pestanas,
        objetos=objetos,
        unidades_programa=unidades,
        no_extraido=[NoExtraido(
            campo="objetos",
            razon="de los objetos de la biblioteca solo se registran tipo y nombre (y el código de sus unidades de programa); "
            "sus propiedades y triggers se ven en los formularios que los heredan",
        )] if any(not o.startswith("ProgramUnit:") for o in objetos) else [],
    )


# ---------------------------------------------------------------------------- extractor

_CONSTRUCTORES = {"FormModule": _formulario, "MenuModule": _menu, "ObjectLibrary": _biblioteca}


class ExtractorFormsXml:
    nombre = "forms_xml"
    version = "4"
    tipos_archivo = ("xml_forms",)

    def extraer(self, ruta: Path, relativa: str, sha256: str) -> list[Artefacto]:
        raiz, errores, ne_codificacion = parsear_xml(ruta)
        if raiz is None or _local(raiz) != "Module":
            raise ValueError(f"no es un XML de frmf2xml: la raíz es {None if raiz is None else _local(raiz)!r}, se esperaba 'Module'")
        version = _attrs(raiz).get("version")
        artefactos: list[Artefacto] = []
        for modulo in raiz:
            if not isinstance(modulo.tag, str) or _local(modulo) not in _CONSTRUCTORES:
                continue
            if not _attrs(modulo).get("Name"):
                continue  # módulo truncado sin nombre: no hay nada fiable que extraer
            lx = _Lector(relativa, sha256, _rutinas(modulo))
            art = _CONSTRUCTORES[_local(modulo)](lx, modulo, version)
            if errores:
                # XML dañado que lxml pudo recuperar en parte: se usa, con confianza media.
                art.confianza = "media"
                art.no_extraido.append(NoExtraido(campo="xml", razon="XML con errores; se recuperó lo legible: " + "; ".join(errores[:5])))
            if ne_codificacion:
                art.confianza = "media"
                art.no_extraido += ne_codificacion
            if any(_U_FFFD in v for n in modulo.iter() if isinstance(n.tag, str) for v in n.attrib.values()):
                # Caracteres perdidos en la conversión: si hay otra fuente del mismo módulo, gana ella.
                art.confianza = "media"
            artefactos.append(art)
        if not artefactos:
            detalle = f": {'; '.join(errores[:3])}" if errores else ""
            raise ValueError(f"el XML no contiene un FormModule, MenuModule u ObjectLibrary con nombre{detalle}")
        return artefactos

