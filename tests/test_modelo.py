import json

import pytest
from pydantic import ValidationError

from legacy_extractor.cli import RAIZ_PROYECTO
from legacy_extractor.model import (
    ADAPTADOR_DOCUMENTO,
    SCHEMA_VERSION,
    DocumentoArtefacto,
    Formulario,
    Origen,
    json_schema,
    ruta_esquema,
)


def _form(**extra):
    return Formulario(
        id="formulario:F", nombre="F", confianza="alta",
        origen=Origen(fuente="xml_oficial", archivo="F_fmb.xml"), **extra,
    )


def test_esquema_publicado_esta_al_dia():
    publicado = json.loads(ruta_esquema(RAIZ_PROYECTO).read_text(encoding="utf-8"))
    assert publicado == json_schema(), "Ejecuta: legacy-extractor esquema"
    assert publicado["schema_version"] == SCHEMA_VERSION


def test_ida_y_vuelta_con_discriminador():
    doc = DocumentoArtefacto(artefacto=_form(titulo="Órdenes ñ"))
    datos = json.loads(doc.model_dump_json())
    leido = ADAPTADOR_DOCUMENTO.validate_python(datos)
    assert isinstance(leido.artefacto, Formulario)
    assert leido == doc


def test_rechaza_campos_desconocidos_y_confianza_invalida():
    with pytest.raises(ValidationError):
        _form(campo_inventado=1)
    with pytest.raises(ValidationError):
        Formulario(id="x", nombre="x", confianza="altisima", origen=Origen(fuente="bd", archivo="x"))


def test_no_extraido_registra_razon():
    f = _form(no_extraido=[{"campo": "titulo", "razon": "propiedad ausente en el XML"}])
    assert f.no_extraido[0].razon


def test_campos_1_1_0_ida_y_vuelta():
    from legacy_extractor.model import Bloque, ColumnaFuente, ElementoLista, Item

    o = Origen(fuente="xml_oficial", archivo="F_fmb.xml")
    item = Item(
        nombre="TIPO", origen=o, confianza="alta", tipo="lista", copia_valor_de="M.ID",
        elementos_lista=[ElementoLista(etiqueta="Dine In", valor="Dine-in")],
    )
    bloque = Bloque(
        nombre="B", origen=o, confianza="alta", items=[item],
        columnas_fuente=[ColumnaFuente(nombre="ID", tipo_dato="NUMBER", obligatorio=True, escala=-127)],
    )
    doc = DocumentoArtefacto(artefacto=_form(modulo_menu="DEFAULT&SMARTBAR", bloques=[bloque]))
    leido = ADAPTADOR_DOCUMENTO.validate_python(json.loads(doc.model_dump_json()))
    assert leido == doc
