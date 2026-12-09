"""Extractor de XML de frmf2xml.

Fixtures:
- tests/fixtures/sinteticos/*.xml: generados por frmf2xml 12.2.1.4 real a partir de fuentes
  escritas a mano (fuente/), para lo que las muestras no cubren (menús, .olb, alertas, ...).
- tests/fixtures/sinteticos/dump_all/: los mismos módulos con `frmf2xml DUMP=ALL`.
- $LX_MUESTRAS_XML: XML reales (se omiten si no están).
- tests/golden/: salida esperada. Regenerar con LX_ACTUALIZAR_GOLDEN=1 y revisar el diff.
"""

import json
import os
import shutil
from pathlib import Path

import pytest

from legacy_extractor.extractors.forms_xml import ExtractorFormsXml, decodificar, version_legible
from legacy_extractor.pipeline import analizar

FIXTURES = Path(__file__).parent / "fixtures"
SINTETICOS = FIXTURES / "sinteticos"
GOLDEN = Path(__file__).parent / "golden"


def _extraer(ruta: Path):
    (art,) = ExtractorFormsXml().extraer(ruta, ruta.name, "0" * 64)
    return art


def _hallazgos(codigo):
    return [(h.categoria, h.simbolo) for h in codigo.hallazgos]


def test_decodificacion_y_version():
    assert decodificar("A;&#10;B&#x41;") == "A;\nBA"
    assert version_legible("122010400") == "12.2.1.4.0"
    assert version_legible("raro") == "raro"


def test_formulario_sintetico():
    f = _extraer(SINTETICOS / "SINT_FORM_fmb.xml")
    assert (f.id, f.version_herramienta_oracle, f.modulo_menu) == ("formulario:SINT_FORM", "12.2.1.4.0", "SINT_MENU")
    assert f.librerias_adjuntas == ["LIBPRUEBA"] and f.grupos_objetos == ["OG_COMUN"]
    sin, pagos = f.bloques
    assert (sin.fuente_datos.tipo, sin.fuente_datos.texto) == ("from_query", "SELECT s.id, s.estado FROM siniestros s WHERE s.ramo = 'AUTOS'")
    assert (sin.permite_insercion, sin.permite_borrado, sin.modo_bloqueo, sin.registros_visibles) == (False, True, "Delayed", 10)
    assert (pagos.fuente_datos.tipo, pagos.fuente_datos.nombre, pagos.dml_target) == ("procedimiento", "PKG_PAGOS.CONSULTA", "PAGOS")
    items = {i.nombre: i for i in sin.items}
    assert [(e.etiqueta, e.valor) for e in items["ESTADO"].elementos_lista] == [("Abierto", "A"), ("Cerrado", "C")]
    assert items["URGENTE"].propiedades == {"CheckedValue": "S", "UncheckedValue": "N"}
    assert items["TOTAL"].calculo.expresion == "NVL(:SINIESTROS.ID,0) * 2"
    assert (items["CONTEO"].calculo.funcion_resumen, items["CONTEO"].calculo.item_resumido) == ("Count", "ID")
    assert (items["ID"].obligatorio, items["ID"].longitud, items["ID"].pestana) == (True, 30, "TP_GENERAL")
    assert sin.triggers[0].ejecucion == "after"
    tabs = f.canvas[0]
    assert (tabs.tipo, tabs.pestanas, tabs.items[:2]) == ("pestanas", ["TP_GENERAL", "TP_DETALLE"], ["SINIESTROS.ID", "SINIESTROS.ESTADO"])
    assert [(w.tipo, w.modal) for w in f.ventanas] == [("document", False), ("dialog", True)]
    assert [(a.estilo, a.botones) for a in f.alertas] == [("Caution", ["Sí", "No"]), ("Stop", ["OK", "Cancel"])]
    assert [(p.nombre, p.tipo_dato, p.valor_inicial) for p in f.parametros] == [("P_SINIESTRO", "Number", "0"), ("P_MODO", "Char", None)]
    assert [u.tipo for u in f.unidades_programa] == ["paquete_especificacion", "paquete_cuerpo", "funcion"]
    assert "q'[it's & ok]'" in f.unidades_programa[1].codigo.texto
    assert f.grupos_registros[0].columnas[0].valores == ["AUT", "VID"]
    assert (f.objetos_reporte[0].archivo, f.objetos_reporte[0].bloque_datos) == ("SINIESTROS_RPT", "SINIESTROS")
    wnfi = f.triggers[0].codigo
    assert wnfi.lineas == 8 and wnfi.linea_inicio_archivo == f.triggers[0].origen.linea
    for esperado in [
        ("variable_global", ":GLOBAL.ORIGEN"), ("parametro", ":PARAMETER.P_MODO"),
        ("interfaz_dinamica", "SET_ITEM_PROPERTY"), ("alto_riesgo", "CREATE_TIMER"), ("sql_dinamico", "EXECUTE IMMEDIATE"),
    ]:
        assert esperado in _hallazgos(wnfi), esperado


def test_menu_sintetico():
    m = _extraer(SINTETICOS / "SINT_MENU_mmb.xml")
    assert (m.id, m.menu_principal, m.roles, m.usa_seguridad) == ("menu:SINT_MENU", "MENU_PRINCIPAL", ["ADMIN", "SUSCRIPTOR"], True)
    assert _hallazgos(m.codigo_inicio) == [("variable_global", ":GLOBAL.USUARIO"), ("sesion_bd", "USER"), ("variable_global", ":GLOBAL.RAMO")]
    principal, polizas = m.menus
    assert [(i.nombre, i.tipo_comando, i.submenu) for i in principal.items] == [
        ("POLIZAS", "menu", "MENU_POLIZAS"), ("SEP1", "nulo", None), ("SALIR", "plsql", None),
    ]
    emitir = polizas.items[0]
    assert (emitir.etiqueta, emitir.roles, emitir.formularios_llamados) == ("Emitir & cotizar", ["SUSCRIPTOR"], ["COTIZA", "EMISION"])
    assert ("alto_riesgo", "HOST") in _hallazgos(polizas.items[1].codigo)
    assert m.unidades_programa[0].tipo == "funcion"


def test_biblioteca_objetos_sintetica():
    b = _extraer(SINTETICOS / "SINT_OLB_olb.xml")
    assert (b.id, b.pestanas) == ("biblioteca_objetos:SINT_OLB", ["ESTANDAR", "BLOQUES"])
    assert b.objetos == ["VisualAttribute:VA_OBLIGATORIO", "ProgramUnit:VALIDA_RUT", "Block:BLK_AUDITORIA"]
    assert b.unidades_programa[0].codigo.lineas == 6
    assert b.no_extraido  # los objetos no se modelan en detalle y se dice


@pytest.mark.parametrize("nombre", ["SINT_FORM_fmb.xml", "SINT_MENU_mmb.xml"])
def test_dump_all_equivale_a_dump_overridden(nombre):
    """La tabla DEFECTOS reproduce lo que frmf2xml omite: ambos formatos dan el mismo modelo."""

    def limpio(o):
        if isinstance(o, dict):
            return {k: limpio(v) for k, v in o.items() if k not in ("origen", "propiedades", "linea_inicio_archivo")}
        return [limpio(x) for x in o] if isinstance(o, list) else o

    normal = limpio(_extraer(SINTETICOS / nombre).model_dump())
    completo = limpio(_extraer(SINTETICOS / "dump_all" / nombre).model_dump())
    assert normal == completo


def test_caracteres_perdidos_se_marcan():
    f = _extraer(FIXTURES / "robustez" / "MAIN_MENU_ufffd_fmb.xml")
    assert f.confianza == "media"
    marcados = [i for b in f.bloques for i in b.items if any(n.campo == "etiqueta" for n in i.no_extraido)]
    assert len(marcados) == 6 and all(i.etiqueta is None for i in marcados)


def test_xml_danado_y_ajeno(tmp_path):
    truncado = tmp_path / "T_fmb.xml"
    truncado.write_text('<Module version="122010400"><FormModule Name="T"><Block Name="B">', encoding="utf-8")
    f = _extraer(truncado)
    assert f.confianza == "media" and f.bloques[0].nombre == "B" and f.no_extraido[-1].campo == "xml"
    for contenido in ["<Module><FormModule", "<otro/>", ""]:
        malo = tmp_path / "M_fmb.xml"
        malo.write_text(contenido, encoding="utf-8")
        with pytest.raises(Exception):
            ExtractorFormsXml().extraer(malo, malo.name, "0")


def test_muestras_reales(muestras_xml):
    arts = [_extraer(f) for f in sorted(muestras_xml.glob("*_fmb.xml"))]
    bloques = [b for f in arts for b in f.bloques]
    items = [i for b in bloques for i in b.items]
    triggers = sum(len(f.triggers) + sum(len(b.triggers) + sum(len(i.triggers) for i in b.items) for b in f.bloques) for f in arts)
    # Conteos de la revisión de muestras (context.md §7).
    assert (len(bloques), len(items), triggers) == (8, 92, 65)
    assert sum(len(f.unidades_programa) for f in arts) == 4
    assert sum(len(f.lovs) for f in arts) == 2
    assert [r.bloque_detalle for f in arts for r in f.relaciones] == ["ORDER_ITEMS"]
    assert all(f.version_herramienta_oracle == "12.2.1.4.0" for f in arts)
    orders = next(f for f in arts if f.nombre == "ORDERS")
    ctrl = next(b for b in orders.bloques if b.nombre == "CTRL")
    assert ctrl.es_control and all(i.es_base_datos is False for i in ctrl.items)
    fk = next(i for b in orders.bloques for i in b.items if i.nombre == "ORDER_ID_FK")
    assert fk.copia_valor_de == "ORDERS.ORDER_ID"
    menu = next(f for f in arts if f.nombre == "MAIN_MENU")
    destinos = {h.valor for t in (i.triggers for b in menu.bloques for i in b.items) for x in t for h in x.codigo.hallazgos if h.simbolo == "CALL_FORM"}
    assert destinos == {"CUSTOMERS_FORM", "CATEGORIES_FORM", "EMPLOYEES_FORM", "PRODUCT_FORM", "ORDERS"}


def _comparar_golden(entrada: Path, salida: Path, golden: Path) -> None:
    ejec = analizar(entrada, salida, usar_cache=False)
    assert not [r for r in ejec.archivos if r.estado == "error"]
    generados = {p.relative_to(salida / "modelo").as_posix(): p for p in (salida / "modelo").rglob("*.json")}
    if os.environ.get("LX_ACTUALIZAR_GOLDEN") == "1":
        shutil.rmtree(golden, ignore_errors=True)
        for rel, p in generados.items():
            (golden / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, golden / rel)
    esperados = {p.relative_to(golden).as_posix() for p in golden.rglob("*.json")}
    assert set(generados) == esperados, "Regenerar con LX_ACTUALIZAR_GOLDEN=1 y revisar el diff"
    for rel, p in generados.items():
        assert json.loads(p.read_text(encoding="utf-8")) == json.loads((golden / rel).read_text(encoding="utf-8")), rel


def test_golden_sinteticos(tmp_path):
    entrada = tmp_path / "entrada"
    entrada.mkdir()
    bd = SINTETICOS.parent / "bd"  # instantáneas de la BD de docker/ (paso 6)
    for f in [*SINTETICOS.glob("*.xml"), *SINTETICOS.glob("pld/*.pld"), *SINTETICOS.glob("reportes/*.xml"), *bd.glob("*.lxbd.json")]:
        shutil.copy(f, entrada)
    _comparar_golden(entrada, tmp_path / "salida", GOLDEN / "sinteticos")


def test_golden_muestras(muestras_xml, tmp_path):
    _comparar_golden(muestras_xml, tmp_path / "salida", GOLDEN / "muestras")
