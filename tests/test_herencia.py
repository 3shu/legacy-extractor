"""Herencia de objetos subclasificados (herencia.py) y objetos de grupos ausentes (forms_xml).

Fixtures en tests/fixtures/herencia/: escritos a mano con la forma que frmf2xml 12.2.1.4 da a la
herencia en módulos 10g reales (ParentModule/ParentName/ParentFilename en el objeto subclasificado,
SubclassSubObject="true" en sus hijos, sin TriggerText cuando no se sobrescribe). Sin código de clientes.
"""

import json
import shutil
from pathlib import Path

from legacy_extractor.extractors.forms_xml import ExtractorFormsXml
from legacy_extractor.analysis.riesgos import codigos
from legacy_extractor.herencia import resolver_herencia
from legacy_extractor.pipeline import analizar

HERENCIA = Path(__file__).parent / "fixtures" / "herencia"


def _extraer(nombre):
    (a,) = ExtractorFormsXml().extraer(HERENCIA / nombre, nombre, "0" * 64)
    return a


def _trigger(f, nombre):
    return next(t for t in f.triggers if t.nombre == nombre)


def test_referencia_al_padre_y_objetos_ausentes():
    hijo = _extraer("HIJO_fmb.xml")
    on_error = _trigger(hijo, "ON-ERROR")
    assert on_error.codigo is None
    assert (on_error.hereda_de.modulo, on_error.hereda_de.objeto, on_error.hereda_de.archivo) == ("PADRE", "ON-ERROR", "PADRE.FMB")
    # hijo heredado de un bloque subclasificado: la ruta en el padre se arma desde el ancestro con ParentModule
    wbp = hijo.bloques[0].items[0].triggers[0]
    assert (wbp.hereda_de.modulo, wbp.hereda_de.objeto) == ("PADRE", "TB_CTRL.BTN_ULTIMO.WHEN-BUTTON-PRESSED")
    assert hijo.unidades_programa[0].hereda_de.objeto == "P_COMUN"
    # objetos del grupo sin objeto real (ON-ERROR sí está): el formulario no queda como completo
    assert hijo.confianza == "media"
    (ne,) = [n for n in hijo.no_extraido if n.campo == "grupos_objetos"]
    assert "STD (heredado de PADRE)" in ne.razon and "AL_FALTA, TOOLBAR" in ne.razon and "ON-ERROR" not in ne.razon
    padre = _extraer("PADRE_fmb.xml")
    assert padre.confianza == "alta" and _trigger(padre, "ON-ERROR").hereda_de is None


def test_resolver_herencia():
    hijo, padre = _extraer("HIJO_fmb.xml"), _extraer("PADRE_fmb.xml")
    avisos = []
    resolver_herencia([hijo, padre], avisos)
    on_error = _trigger(hijo, "ON-ERROR")
    assert on_error.codigo.texto == "MESSAGE(ERROR_TEXT);" and on_error.no_extraido == []
    assert on_error.hereda_de.origen_codigo.archivo == "PADRE_fmb.xml"
    assert hijo.bloques[0].items[0].triggers[0].codigo.texto == "LAST_RECORD;"
    assert "NULL;" in hijo.unidades_programa[0].codigo.texto
    # sobrescrito en el hijo: conserva su código y no apunta al padre
    wnfi = _trigger(hijo, "WHEN-NEW-FORM-INSTANCE")
    assert wnfi.codigo.texto == "GO_BLOCK('TB_CTRL');" and wnfi.hereda_de.origen_codigo is None
    # padre ausente, directo o en la cadena (HIJO -> PADRE -> ABUELO)
    for nombre, ref in (("ON-MESSAGE", "AUSENTE.ON-MESSAGE"), ("KEY-EXIT", "ABUELO.KEY-EXIT")):
        t = _trigger(hijo, nombre)
        assert t.codigo is None
        assert [n.razon for n in t.no_extraido] == [f"heredado de {ref}; fuente no disponible"]
    # vacío en el padre: resuelto sin código y sin no_extraido; objeto ausente en el padre: no_extraido
    kp = _trigger(hijo, "KEY-PRVBLK")
    assert kp.codigo is None and kp.no_extraido == [] and kp.hereda_de.origen_codigo.archivo == "PADRE_fmb.xml"
    assert [n.razon for n in _trigger(hijo, "WHEN-NEW-ITEM-INSTANCE").no_extraido] == [
        "heredado de PADRE.WHEN-NEW-ITEM-INSTANCE; el objeto no está en el módulo padre"]
    assert avisos == ["herencia: 4 trigger(s)/unidad(es) con el código del módulo padre, 1 vacíos en el padre; "
                      "4 sin resolver: ABUELO (2), AUSENTE (1), PADRE (1)"]


def test_codigo_heredado_no_suma_en_el_hijo():
    hijo, padre = _extraer("HIJO_fmb.xml"), _extraer("PADRE_fmb.xml")
    resolver_herencia([hijo, padre], [])
    assert len(list(codigos(hijo))) == 5  # 4 heredados + el sobrescrito
    assert [c.texto for _, c in codigos(hijo, heredado=False)] == ["GO_BLOCK('TB_CTRL');"]


def test_pipeline_resuelve_e_idempotente(tmp_path):
    entrada = tmp_path / "entrada"
    shutil.copytree(HERENCIA, entrada)
    analizar(entrada, tmp_path / "salida")

    hijo = json.loads((tmp_path / "salida/modelo/formulario/HIJO.json").read_text(encoding="utf-8"))["artefacto"]
    assert next(t for t in hijo["triggers"] if t["nombre"] == "ON-ERROR")["codigo"]["texto"] == "MESSAGE(ERROR_TEXT);"
    # segunda ejecución desde la caché: mismo resultado (la resolución no se guarda en la caché)
    antes = (tmp_path / "salida/modelo/formulario/HIJO.json").read_text()
    ejec = analizar(entrada, tmp_path / "salida")
    assert {r.estado for r in ejec.archivos} == {"cache"}
    assert (tmp_path / "salida/modelo/formulario/HIJO.json").read_text() == antes


def test_cache_distingue_archivos_identicos(tmp_path):
    entrada = tmp_path / "entrada"
    entrada.mkdir()
    for n in ("A_fmb.xml", "B_fmb.xml"):
        shutil.copy(HERENCIA / "PADRE_fmb.xml", entrada / n)
    avisos = analizar(entrada, tmp_path / "salida").avisos
    assert any("A_fmb.xml, B_fmb.xml" in a for a in avisos), avisos
    assert any("A_fmb.xml, B_fmb.xml" in a for a in analizar(entrada, tmp_path / "salida").avisos)
