"""Modelo canónico del sistema heredado (Oracle Forms/Reports + base de datos).

Reglas del modelo:
- Claves en español; nombres de clases en español para que coincidan con la documentación.
- Todo elemento extraído hereda de `Elemento`: registra su origen (fuente, archivo, hash,
  línea), su nivel de confianza, lo que no se pudo extraer (con la razón) y las
  discrepancias entre fuentes.
- Nunca se inventa información: un campo desconocido queda en None y, si importa,
  se anota en `no_extraido`.
- Sin marcas de tiempo: el mismo insumo produce el mismo JSON (idempotencia).
  Las fechas van solo en reporte_ejecucion.json.
- Versionado semántico en SCHEMA_VERSION: campo nuevo opcional = versión menor;
  renombrar, quitar o cambiar el tipo de un campo = versión mayor.
"""

from __future__ import annotations

import json
from enum import Enum
from functools import cache
from pathlib import Path
from typing import Annotated, Literal, Union, get_args

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

SCHEMA_VERSION = "1.4.0"


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)


# --------------------------------------------------------------------------- comunes


class Fuente(str, Enum):
    xml_oficial = "xml_oficial"  # frmf2xml (.fmb/.mmb/.olb)
    pld = "pld"  # texto de librería generado desde .pll
    xml_reportes = "xml_reportes"  # rwconverter (.rdf -> .xml)
    bd = "bd"  # diccionario de datos / DBMS_METADATA
    binario = "binario"  # lectura heurística del binario


class Confianza(str, Enum):
    alta = "alta"
    media = "media"
    baja = "baja"


# Orden usado por la resolución de discrepancias (mayor gana).
RANGO_CONFIANZA = {"alta": 3, "media": 2, "baja": 1}


class Origen(_Base):
    fuente: Fuente
    archivo: str = Field(description="Ruta relativa a la carpeta de entrada, con '/'")
    sha256: str | None = None
    linea: int | None = Field(None, description="Línea en el archivo de origen, si se conoce")


class NoExtraido(_Base):
    campo: str
    razon: str


class Discrepancia(_Base):
    campo: str
    fuente_elegida: Fuente
    valor_elegido: str | None
    fuente_descartada: Fuente
    valor_descartado: str | None


class Elemento(_Base):
    nombre: str
    origen: Origen
    confianza: Confianza
    no_extraido: list[NoExtraido] = []
    discrepancias: list[Discrepancia] = []


# --------------------------------------------------------------------------- PL/SQL


class CategoriaHallazgo(str, Enum):
    variable_global = "variable_global"
    variable_system = "variable_system"
    parametro = "parametro"
    referencia_item = "referencia_item"
    navegacion = "navegacion"
    lista_parametros = "lista_parametros"
    interfaz_dinamica = "interfaz_dinamica"
    transaccion = "transaccion"
    consulta = "consulta"
    sql_dinamico = "sql_dinamico"
    grupo_registros = "grupo_registros"
    control_errores = "control_errores"
    mensaje = "mensaje"
    alto_riesgo = "alto_riesgo"
    sesion_bd = "sesion_bd"
    seguridad = "seguridad"
    bloqueo = "bloqueo"
    estado_paquete = "estado_paquete"  # variable de paquete: estado por sesión
    builtin = "builtin"
    llamada = "llamada"  # rutina no built-in: unidad local, librería o BD (la resuelve el análisis)
    desconocido = "desconocido"  # nombre sin calificar ausente del catálogo de built-ins


class Hallazgo(_Base):
    """Comportamiento detectado por el analizador PL/SQL dentro de un bloque de código."""

    categoria: CategoriaHallazgo
    simbolo: str = Field(description="Built-in o referencia, p. ej. CALL_FORM o :GLOBAL.X")
    acceso: Literal["lectura", "escritura"] | None = None
    argumentos: list[str | None] = Field(
        [], description="Argumentos literales; None si el argumento no es literal"
    )
    propiedad: str | None = None
    valor: str | None = None
    linea: int = Field(description="Línea dentro del bloque de código (1 = primera)")
    columna: int
    riesgo: Literal["alto", "medio", "bajo"] | None = None


class Codigo(_Base):
    texto: str
    lineas: int
    linea_inicio_archivo: int | None = Field(
        None, description="Línea del archivo de origen donde empieza el código, si se conoce"
    )
    hallazgos: list[Hallazgo] = []


class Herencia(_Base):
    """Objeto subclasificado de otro módulo (ParentModule de frmf2xml, propio o del ancestro más cercano)."""

    modulo: str = Field(description="Módulo padre en mayúsculas (ParentModule)")
    objeto: str = Field(description="Ruta del objeto en el módulo padre: NOMBRE, BLOQUE.NOMBRE o BLOQUE.ITEM.NOMBRE")
    archivo: str | None = Field(None, description="ParentFilename tal como lo guarda el módulo")
    origen_codigo: Origen | None = Field(
        None, description="De dónde se tomó el código cuando el módulo no lo trae y se resolvió desde el padre"
    )


class Trigger(Elemento):
    nivel: Literal["formulario", "bloque", "item", "reporte", "formato", "tabla", "menu"]
    ambito: str = Field(description="Ruta calificada: FORM, BLOQUE o BLOQUE.ITEM")
    ejecucion: Literal["before", "after", "override"] | None = None
    codigo: Codigo | None = None
    hereda_de: Herencia | None = None


class UnidadPrograma(Elemento):
    tipo: Literal[
        "procedimiento",
        "funcion",
        "paquete_especificacion",
        "paquete_cuerpo",
        "tipo",
        "desconocido",
    ]
    codigo: Codigo | None = None
    hereda_de: Herencia | None = None


# --------------------------------------------------------------------------- Forms


class Parametro(Elemento):
    tipo_dato: str | None = None
    longitud: int | None = None
    valor_inicial: str | None = None


class Ventana(Elemento):
    titulo: str | None = None
    tipo: str | None = Field(None, description="document, dialog, ...")
    modal: bool | None = None


class Canvas(Elemento):
    tipo: Literal["contenido", "apilado", "pestanas", "barra_herramientas", "desconocido"]
    ventana: str | None = None
    pestanas: list[str] = []
    items: list[str] = Field([], description="BLOQUE.ITEM que se muestran en el canvas")


class Calculo(_Base):
    modo: Literal["formula", "resumen"]
    expresion: str | None = None
    funcion_resumen: str | None = None
    bloque_resumido: str | None = None
    item_resumido: str | None = None


class ElementoLista(_Base):
    etiqueta: str
    valor: str | None = None


class Item(Elemento):
    tipo: Literal[
        "texto", "lista", "checkbox", "boton", "radio", "display", "imagen", "chart",
        "bean", "ole", "otro", "desconocido",
    ]
    columna: str | None = None
    es_base_datos: bool | None = None
    tipo_dato: str | None = None
    longitud: int | None = None
    obligatorio: bool | None = None
    valor_inicial: str | None = None
    mascara_formato: str | None = None
    lov: str | None = None
    valida_desde_lista: bool | None = None
    elementos_lista: list[ElementoLista] = Field([], description="Valores de un ítem de lista, en orden")
    copia_valor_de: str | None = Field(None, description="BLOQUE.ITEM del que copia su valor (llave en detalle)")
    calculo: Calculo | None = None
    canvas: str | None = None
    pestana: str | None = None
    etiqueta: str | None = None
    propiedades: dict[str, str] = {}
    triggers: list[Trigger] = []


class FuenteDatos(_Base):
    tipo: Literal["tabla", "vista", "procedimiento", "from_query", "ninguna", "desconocido"]
    nombre: str | None = None
    texto: str | None = Field(None, description="Consulta si es FROM clause query")


class ColumnaFuente(_Base):
    nombre: str
    tipo_dato: str | None = None
    obligatorio: bool | None = None
    longitud: int | None = None
    precision: int | None = None
    escala: int | None = None


class Bloque(Elemento):
    es_control: bool | None = None
    fuente_datos: FuenteDatos | None = None
    dml_target: str | None = None
    where_defecto: str | None = None
    order_by_defecto: str | None = None
    permite_consulta: bool | None = None
    permite_insercion: bool | None = None
    permite_actualizacion: bool | None = None
    permite_borrado: bool | None = None
    registros_visibles: int | None = None
    columnas_fuente: list[ColumnaFuente] = Field([], description="Columnas de la fuente de datos del bloque")
    modo_bloqueo: str | None = None
    propiedades: dict[str, str] = {}
    items: list[Item] = []
    triggers: list[Trigger] = []


class Relacion(Elemento):
    bloque_maestro: str
    bloque_detalle: str
    condicion: str | None = None
    borrado: Literal["cascading", "isolated", "non_isolated"] | None = None
    coordinacion_diferida: bool | None = None
    coordinacion_automatica: bool | None = None


class ColumnaGrupo(_Base):
    nombre: str
    tipo_dato: str | None = None
    valores: list[str] = Field([], description="Filas de un grupo estático, en orden")


class GrupoRegistros(Elemento):
    tipo: Literal["estatico", "consulta", "desconocido"]
    consulta: str | None = None
    columnas: list[ColumnaGrupo] = []


class MapeoLov(_Base):
    columna: str
    item_retorno: str | None = None


class Lov(Elemento):
    grupo_registros: str | None = None
    titulo: str | None = None
    columnas: list[MapeoLov] = []


class Alerta(Elemento):
    titulo: str | None = None
    mensaje: str | None = None
    estilo: str | None = None
    botones: list[str] = []


class AtributoVisual(Elemento):
    propiedades: dict[str, str] = {}


class Timer(Elemento):
    intervalo_ms: int | None = None
    repetir: bool | None = None


class ObjetoReporte(Elemento):
    """Objeto Report de un formulario (RUN_REPORT_OBJECT)."""

    archivo: str | None = None
    bloque_datos: str | None = None


class Riesgo(_Base):
    """Riesgo de migración del artefacto (analysis/riesgos.py). Se recalcula en cada ejecución."""

    tipo: Literal[
        "sesion", "estado_paquete", "bloqueo", "seguridad", "alto_riesgo", "sql_dinamico",
        "transaccion_multibloque", "seguridad_menu", "reporte_complejo", "codigo_envuelto",
        "objeto_invalido",
    ]
    nivel: Literal["alto", "medio", "bajo"]
    descripcion: str
    evidencias: list[str] = Field([], description="Dónde se detectó: ruta (línea): símbolo")


class Artefacto(Elemento):
    """Base de un archivo/módulo del sistema heredado."""

    id: str = Field(description="Identificador estable: <tipo>:<NOMBRE>")
    fuentes_usadas: list[Fuente] = []
    version_herramienta_oracle: str | None = Field(
        None, description="Versión de Forms/Reports detectada en el archivo, si existe"
    )
    riesgos: list[Riesgo] = []


class Formulario(Artefacto):
    tipo: Literal["formulario"] = "formulario"
    titulo: str | None = None
    modulo_menu: str | None = Field(None, description="Menú asociado al formulario (propiedad MenuModule)")
    parametros: list[Parametro] = []
    librerias_adjuntas: list[str] = []
    grupos_objetos: list[str] = []
    propiedades: dict[str, str] = {}
    ventanas: list[Ventana] = []
    canvas: list[Canvas] = []
    bloques: list[Bloque] = []
    relaciones: list[Relacion] = []
    lovs: list[Lov] = []
    grupos_registros: list[GrupoRegistros] = []
    triggers: list[Trigger] = []
    unidades_programa: list[UnidadPrograma] = []
    alertas: list[Alerta] = []
    atributos_visuales: list[AtributoVisual] = []
    timers: list[Timer] = []
    objetos_reporte: list[ObjetoReporte] = []


class BibliotecaObjetos(Artefacto):
    """.olb: se modela como contenedor de objetos reutilizables (subclases)."""

    tipo: Literal["biblioteca_objetos"] = "biblioteca_objetos"
    pestanas: list[str] = []
    objetos: list[str] = Field([], description="TIPO:NOMBRE de cada objeto")
    unidades_programa: list[UnidadPrograma] = []


# --------------------------------------------------------------------------- Menús


class ItemMenu(Elemento):
    etiqueta: str | None = None
    tipo_comando: Literal["plsql", "menu", "formulario", "nulo", "otro", "desconocido"] | None = None
    codigo: Codigo | None = None
    submenu: str | None = None
    roles: list[str] = []
    formularios_llamados: list[str] = []


class SubMenu(Elemento):
    items: list[ItemMenu] = []


class Menu(Artefacto):
    tipo: Literal["menu"] = "menu"
    menu_principal: str | None = None
    menus: list[SubMenu] = []
    roles: list[str] = []
    usa_seguridad: bool | None = None
    codigo_inicio: Codigo | None = None
    librerias_adjuntas: list[str] = []
    unidades_programa: list[UnidadPrograma] = []


# --------------------------------------------------------------------------- Librerías


class Libreria(Artefacto):
    tipo: Literal["libreria"] = "libreria"
    unidades_programa: list[UnidadPrograma] = []
    librerias_adjuntas: list[str] = []
    adjuntada_por: list[str] = Field([], description="Ids de artefactos que la adjuntan (lo llena el análisis)")


# --------------------------------------------------------------------------- Reportes


class ParametroReporte(Elemento):
    es_sistema: bool
    tipo_dato: str | None = None
    longitud: int | None = None
    valor_inicial: str | None = None
    lov_consulta: str | None = None
    lov_valores: list[str] = []
    trigger_validacion: Codigo | None = None


class ColumnaReporte(Elemento):
    tipo: Literal["base", "formula", "resumen", "placeholder", "desconocido"]
    tipo_dato: str | None = None
    expresion_origen: str | None = Field(None, description="Columna o expresión de la consulta")
    funcion: Codigo | None = Field(None, description="PL/SQL de fórmula o placeholder")
    funcion_resumen: str | None = None
    columna_resumida: str | None = None
    reinicio: str | None = None


class GrupoReporte(Elemento):
    consulta: str | None = None
    grupo_padre: str | None = None
    columnas: list[ColumnaReporte] = []
    filtro: Codigo | None = None


class ConsultaReporte(Elemento):
    sql: str | None = None


class EnlaceDatos(Elemento):
    grupo_padre: str | None = None
    columna_padre: str | None = None
    consulta_hija: str
    columna_hija: str | None = None
    condicion: str | None = None
    clausula: str | None = None


class NodoLayout(_Base):
    tipo: Literal[
        "seccion", "marco", "repetidor", "campo", "texto", "matriz", "imagen", "linea",
        "boton", "grafico", "otro",
    ]
    nombre: str
    origen_datos: str | None = Field(None, description="Grupo (repetidor) o columna (campo)")
    trigger_formato: Codigo | None = None
    propiedades: dict[str, str] = Field({}, description="Cortes de página, márgenes, etc.")
    hijos: list[NodoLayout] = []


class SalidaReporte(_Base):
    formato: str | None = None
    destino: str | None = None
    propiedades: dict[str, str] = {}


class Reporte(Artefacto):
    tipo: Literal["reporte"] = "reporte"
    titulo: str | None = None
    parametros: list[ParametroReporte] = []
    consultas: list[ConsultaReporte] = []
    grupos: list[GrupoReporte] = []
    enlaces: list[EnlaceDatos] = []
    triggers: list[Trigger] = Field([], description="before/after parameter form, before/after report, between pages")
    unidades_programa: list[UnidadPrograma] = []
    librerias_adjuntas: list[str] = []
    layout: list[NodoLayout] = []
    salida: SalidaReporte | None = None


# --------------------------------------------------------------------------- Base de datos


class ColumnaTabla(_Base):
    nombre: str
    tipo_dato: str | None = None
    longitud: int | None = None
    precision: int | None = None
    escala: int | None = None
    nulo: bool | None = None
    valor_defecto: str | None = None


class Restriccion(_Base):
    nombre: str
    tipo: Literal["pk", "uk", "fk", "check", "otro"]
    columnas: list[str] = []
    tabla_referenciada: str | None = None
    columnas_referenciadas: list[str] = []
    condicion: str | None = None
    regla_borrado: str | None = None


class Dependencia(_Base):
    tipo: str
    nombre: str
    esquema: str | None = None


class ObjetoBD(Artefacto):
    tipo: Literal["objeto_bd"] = "objeto_bd"
    esquema: str
    tipo_objeto: Literal[
        "tabla", "vista", "paquete", "cuerpo_paquete", "procedimiento", "funcion", "trigger",
        "tipo", "cuerpo_tipo", "secuencia", "sinonimo", "otro",
    ]
    estado: str | None = None
    codigo: Codigo | None = None
    columnas: list[ColumnaTabla] = []
    restricciones: list[Restriccion] = []
    tabla_trigger: str | None = Field(None, description="Tabla asociada, si es trigger")
    propiedades: dict[str, str] = {}
    dependencias: list[Dependencia] = []


# --------------------------------------------------------------------------- documentos


ArtefactoCualquiera = Annotated[
    Union[Formulario, Menu, Libreria, Reporte, BibliotecaObjetos, ObjetoBD],
    Field(discriminator="tipo"),
]


class DocumentoArtefacto(_Base):
    """Contenido de cada modelo/<tipo>/<NOMBRE>.json."""

    schema_version: str = SCHEMA_VERSION
    artefacto: ArtefactoCualquiera


class EntradaIndice(_Base):
    id: str
    tipo: str
    nombre: str
    archivo_modelo: str
    archivos_origen: list[str]
    fuentes_usadas: list[Fuente]
    confianza: Confianza


class Indice(_Base):
    """Contenido de modelo/indice.json."""

    schema_version: str = SCHEMA_VERSION
    herramienta: str
    version_herramienta: str
    artefactos: list[EntradaIndice] = []


ADAPTADOR_DOCUMENTO = TypeAdapter(DocumentoArtefacto)


def _contiene_modelo(tipo) -> bool:
    return (isinstance(tipo, type) and issubclass(tipo, BaseModel)) or any(_contiene_modelo(a) for a in get_args(tipo))


@cache
def campos_anidados(cls: type[BaseModel]) -> tuple[str, ...]:
    """Campos de `cls` cuyo tipo puede contener otros modelos (para recorrer el árbol sin mirar escalares)."""
    return tuple(n for n, f in cls.model_fields.items() if _contiene_modelo(f.annotation))


def hijos(nodo: BaseModel):
    """(campo, modelo hijo) directos de `nodo`, en orden de declaración."""
    d = nodo.__dict__
    for campo in campos_anidados(type(nodo)):
        valor = d[campo]
        if isinstance(valor, list):
            for v in valor:
                yield campo, v
        elif valor is not None:
            yield campo, valor


def json_schema() -> dict:
    """Esquema JSON publicado: documento de artefacto e índice en un solo archivo."""
    doc = DocumentoArtefacto.model_json_schema()
    idx = Indice.model_json_schema()
    defs = {**doc.pop("$defs", {}), **idx.pop("$defs", {}), "DocumentoArtefacto": doc, "Indice": idx}
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"legacy-extractor/canonical-{SCHEMA_VERSION}.schema.json",
        "title": "Modelo canónico legacy-extractor",
        "schema_version": SCHEMA_VERSION,
        "oneOf": [{"$ref": "#/$defs/DocumentoArtefacto"}, {"$ref": "#/$defs/Indice"}],
        "$defs": dict(sorted(defs.items())),
    }


def ruta_esquema(raiz: Path) -> Path:
    return raiz / "schema" / f"canonical-{SCHEMA_VERSION}.schema.json"


def escribir_esquema(destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(json_schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destino
