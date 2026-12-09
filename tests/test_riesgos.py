"""Detectores de riesgo por artefacto (analysis/riesgos.py). Formularios, menús y librerías se
cubren además en el golden (tests/golden/*/**/riesgos)."""

from pathlib import Path

from legacy_extractor.analysis.riesgos import detectar
from legacy_extractor.extractors.db import ExtractorBd
from legacy_extractor.model import (
    Codigo, ColumnaReporte, ConsultaReporte, GrupoReporte, Origen, Reporte, Trigger, UnidadPrograma,
)
from legacy_extractor.plsql.analyzer import analizar

O = Origen(fuente="xml_reportes", archivo="r.xml")


def _codigo(texto):
    return Codigo(texto=texto, lineas=1, hallazgos=analizar(texto))


def test_reporte_complejo_y_agrupacion_por_categoria():
    grupos = [
        GrupoReporte(nombre=f"G{i}", origen=O, confianza="alta", columnas=[
            ColumnaReporte(nombre=f"CF{i}", origen=O, confianza="alta", tipo="formula", funcion=_codigo("RETURN USER;")),
        ])
        for i in range(5)
    ]
    r = Reporte(
        id="reporte:R", nombre="R", origen=O, confianza="alta", grupos=grupos,
        consultas=[ConsultaReporte(nombre="Q1", origen=O, confianza="alta")],
        triggers=[Trigger(nombre="AFTERREPORT", nivel="reporte", ambito="R", origen=O, confianza="alta",
                          codigo=_codigo("EXECUTE IMMEDIATE v; SRW.DO_SQL('X');"))],
        unidades_programa=[UnidadPrograma(nombre="PKG", origen=O, confianza="alta", tipo="paquete_especificacion",
                                          codigo=_codigo("PACKAGE pkg IS g NUMBER; END;"))],
    )
    riesgos = {x.tipo: x for x in detectar(r)}
    assert riesgos["reporte_complejo"].evidencias == ["grupos: 5 (umbral 4)", "columnas calculadas: 5 (umbral 5)"]
    assert riesgos["sesion"].nivel == "alto" and riesgos["sesion"].evidencias[0] == "G0/CF0/funcion (línea 1): USER"
    assert riesgos["sql_dinamico"].nivel == "alto"  # el mayor de los hallazgos agrupados
    assert riesgos["estado_paquete"].evidencias == ["PKG (línea 1): G"]
    assert list(riesgos) == ["reporte_complejo", "sesion", "sql_dinamico", "estado_paquete"]  # estructura primero, después código


def test_riesgos_de_bd():
    ruta = Path(__file__).parent / "fixtures" / "bd" / "LX_SINT.lxbd.json"
    o = {x.nombre + ":" + x.tipo_objeto: x for x in ExtractorBd().extraer(ruta, ruta.name, "0" * 64)}
    r = lambda k: [(x.tipo, x.nivel, x.evidencias) for x in detectar(o[k])]  # noqa: E731
    assert r("POLIZAS:tabla") == [("sesion", "alto", ["CREADO_POR DEFAULT USER"])]
    assert r("PRC_ENVUELTO:procedimiento") == [("codigo_envuelto", "alto", [])]
    assert r("FNC_INVALIDA:funcion") == [("objeto_invalido", "medio", ["estado INVALID"])]
    assert r("TRG_POLIZAS_AUD:trigger") == [("sesion", "alto", ["TRG_POLIZAS_AUD (línea 9): USER", "TRG_POLIZAS_AUD (línea 10): SYS_CONTEXT"])]
    assert r("CLIENTES:tabla") == []
