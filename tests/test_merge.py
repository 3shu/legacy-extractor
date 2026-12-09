"""Fusión campo a campo (merge.py)."""

from legacy_extractor.merge import fusionar
from legacy_extractor.model import Bloque, Codigo, Formulario, Origen, Trigger


def _form(fuente, confianza, titulo, bloques, archivo):
    o = Origen(fuente=fuente, archivo=archivo)
    return Formulario(id="formulario:F", nombre="F", origen=o, confianza=confianza, titulo=titulo,
                      bloques=[Bloque(nombre=n, origen=o, confianza=confianza, where_defecto=w,
                                      triggers=[Trigger(nombre="T", nivel="bloque", ambito=n, origen=o, confianza=confianza,
                                                        codigo=Codigo(texto=c, lineas=1))] if c else [])
                               for n, w, c in bloques])


def test_gana_la_mayor_confianza_y_registra_discrepancias():
    xml = _form("xml_oficial", "alta", "Uno", [("A", None, "NULL;"), ("SOLO_XML", None, None)], "f.xml")
    binario = _form("binario", "media", "Otro", [("A", "x = 1", "NULL;\n"), ("SOLO_BIN", None, None)], "f.fmb")
    avisos = []
    (f,), archivos = fusionar([binario, xml], avisos)
    assert f.origen.archivo == "f.xml" and f.titulo == "Uno" and f.fuentes_usadas == ["xml_oficial", "binario"]
    assert archivos == {"formulario:F": ["f.xml", "f.fmb"]} and "3 discrepancias" in avisos[0]
    assert [(d.campo, d.fuente_elegida, d.valor_elegido, d.valor_descartado) for d in f.discrepancias] == [
        ("titulo", "xml_oficial", "Uno", "Otro"), ("bloques[SOLO_XML]", "xml_oficial", "presente", None)]
    a = f.bloques[0]
    # El valor que solo trae el binario se toma, y queda registrado; el código igual salvo el espacio final no discrepa.
    assert (a.where_defecto, [(d.campo, d.fuente_elegida) for d in a.discrepancias]) == ("x = 1", [("where_defecto", "binario")])
    assert [(b.nombre, b.origen.fuente) for b in f.bloques] == [("A", "xml_oficial"), ("SOLO_XML", "xml_oficial"), ("SOLO_BIN", "binario")]


def test_sin_duplicados_no_cambia_nada():
    f = _form("xml_oficial", "alta", "Uno", [("A", None, None)], "f.xml")
    (g,), _ = fusionar([f], avisos := [])
    assert g.discrepancias == [] and avisos == [] and g.fuentes_usadas == ["xml_oficial"]
