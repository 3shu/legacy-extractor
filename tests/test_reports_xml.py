"""Extractor de XML de rwconverter.

Fixture SINTÉTICO escrito a mano (tests/fixtures/sinteticos/reportes/): no hay Reports en la VM,
el formato es SUPUESTO hasta tener un XML real de rwconverter.
"""

from pathlib import Path

import pytest

from legacy_extractor.extractors.reports_xml import ExtractorReportsXml
from legacy_extractor.pipeline import clasificar

REP = Path(__file__).parent / "fixtures" / "sinteticos" / "reportes" / "SINT_REP.xml"


def _extraer(ruta: Path):
    (rep,) = ExtractorReportsXml().extraer(ruta, ruta.name, "0" * 64)
    return rep


def _h(codigo):
    return [(h.categoria, h.simbolo) for h in codigo.hallazgos]


def test_reporte_sintetico():
    assert clasificar(REP) == "xml_reporte"
    r = _extraer(REP)
    assert (r.id, r.confianza, r.version_herramienta_oracle) == ("reporte:SINT_REP", "alta", "9.0.2.0.10")
    assert [n.razon for n in r.no_extraido] == ["elementos del XML aún no modelados: parameterForm (1)"]
    p_ramo = r.parametros[0]
    assert (p_ramo.es_sistema, p_ramo.lov_consulta, _h(p_ramo.trigger_validacion)) == (
        False, "SELECT codigo FROM ramos", [("referencia_item", ":P_RAMO")])
    assert (r.salida.formato, r.salida.destino) == ("PDF", "File")
    assert [(g.nombre, g.consulta, g.grupo_padre) for g in r.grupos] == [
        ("G_POLIZA", "Q_POLIZAS", None), ("G_SINIESTRO", "Q_SINIESTROS", "G_POLIZA")]
    cols = {c.nombre: c for c in r.grupos[0].columnas}
    assert (cols["NUMERO"].tipo, cols["NUMERO"].expresion_origen) == ("base", "p.numero")
    assert cols["CF_IVA"].funcion.texto.startswith("function CF_IVAFormula")
    assert (cols["CS_TOTAL"].funcion_resumen, cols["CS_TOTAL"].columna_resumida) == ("sum", "PRIMA")
    e = r.enlaces[0]
    assert (e.grupo_padre, e.columna_padre, e.consulta_hija, e.columna_hija) == ("G_POLIZA", "NUMERO", "Q_SINIESTROS", "POLIZA")
    assert [(t.nombre, _h(t.codigo)) for t in r.triggers] == [
        ("BEFORE REPORT", [("sql_dinamico", "SRW.DO_SQL")]), ("AFTER REPORT", [("mensaje", "SRW.MESSAGE")])]
    # Unidades referenciadas (triggers, fórmulas, validación, formato) no se repiten.
    assert [(u.tipo, u.nombre) for u in r.unidades_programa] == [("paquete_especificacion", "PKG_REP")]
    (main,) = r.layout
    marco, total = main.hijos
    assert (total.tipo, total.origen_datos, total.propiedades) == ("campo", "CS_TOTAL", {"zona": "margin"})
    rep_poliza, texto = marco.hijos
    assert (rep_poliza.tipo, rep_poliza.origen_datos, texto.propiedades["texto"]) == ("repetidor", "G_POLIZA", "Número")
    f_numero = rep_poliza.hijos[0]
    assert ("interfaz_dinamica", "SRW.SET_FOREGROUND_COLOR") in _h(f_numero.trigger_formato)


def test_referencia_rota_y_xml_danado(tmp_path):
    f = tmp_path / "r.xml"
    f.write_text('<report name="r" afterReportTrigger="noexiste"><data><dataSource name="q"><group name="g">'
                 '<dataItem name="c"/></group></dataSource>', encoding="utf-8")
    r = _extraer(f)
    assert (r.id, r.confianza, r.grupos[0].columnas[0].nombre) == ("reporte:R", "media", "C")
    assert r.triggers[0].codigo is None and r.triggers[0].no_extraido[0].campo == "codigo"
    assert {n.campo for n in r.no_extraido} == {"xml"}


@pytest.mark.parametrize("contenido", ["", "<report/>", "<Module/>"])
def test_xml_no_reporte_falla(tmp_path, contenido):
    f = tmp_path / "x.xml"
    f.write_text(contenido, encoding="utf-8")
    with pytest.raises(Exception):
        ExtractorReportsXml().extraer(f, f.name, "0")
