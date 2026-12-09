"""Extractor heurístico de binarios (.fmb/.mmb/.olb/.pll) y fusión con el XML oficial.

Fixtures:
- tests/fixtures/sinteticos/binarios/: binarios creados por Forms 12.2.1.4 (frmxml2f / frmcmp_batch parse=YES)
  a partir de las fuentes de fuente/; su XML de frmf2xml está en tests/fixtures/sinteticos/ y el .pld en pld/.
- $LX_MUESTRAS_BIN: binarios reales cuyo XML está en $LX_MUESTRAS_XML (se omiten si no están).

La precisión se mide fusionando XML (base) y binario: cada diferencia queda como discrepancia.
"""

from pathlib import Path

import pytest

from legacy_extractor.extractors import ros
from legacy_extractor.extractors.binario import ExtractorBinario
from legacy_extractor.extractors.forms_xml import ExtractorFormsXml
from legacy_extractor.extractors.pld import ExtractorPld
from legacy_extractor.merge import fusionar
from legacy_extractor.model import Elemento
from legacy_extractor.pipeline import analizar

SINTETICOS = Path(__file__).parent / "fixtures" / "sinteticos"
BINARIOS = SINTETICOS / "binarios"


def _uno(extractor, ruta: Path):
    (art,) = extractor.extraer(ruta, ruta.name, "0" * 64)
    return art


def _discrepancias(e: Elemento, ruta: str = "") -> list[tuple[str, str | None, str | None]]:
    """(ruta.campo, valor XML, valor binario) de todo el árbol."""
    salida = [(f"{ruta}{d.campo}", d.valor_elegido if d.fuente_elegida == "xml_oficial" else d.valor_descartado,
               d.valor_descartado if d.fuente_elegida == "xml_oficial" else d.valor_elegido) for d in e.discrepancias]
    for campo in type(e).model_fields:
        v = getattr(e, campo)
        for hijo in v if isinstance(v, list) else [v]:
            if isinstance(hijo, Elemento) and campo != "origen":
                salida += _discrepancias(hijo, f"{ruta}{hijo.nombre}.")
    return salida


def _fusion(xml: Path, binario: Path, extractor_base=ExtractorFormsXml()):
    base, otro = _uno(extractor_base, xml), _uno(ExtractorBinario(), binario)
    avisos: list[str] = []
    (art,), _ = fusionar([otro, base], avisos)
    return art, otro


@pytest.mark.parametrize("nombre, esperadas", [
    ("SINT_FORM.fmb", []),
    ("SINT_MENU.mmb", []),
    ("SINT_OLB.olb", []),
    # frmf2xml escribe la fecha con el formato de NLS; el binario guarda el texto tal como se escribió.
    ("SONDA_FORM.fmb", [("P_FECHA.valor_inicial", "01-JAN-2000", "01/01/2000")]),
])
def test_sinteticos_igual_que_xml(nombre, esperadas):
    xml = SINTETICOS / (nombre.replace(".", "_") + ".xml")
    art, binario = _fusion(xml, BINARIOS / nombre)
    assert _discrepancias(art) == esperadas
    assert art.fuentes_usadas == ["xml_oficial", "binario"]
    assert binario.confianza == "media" and binario.origen.fuente == "binario"
    assert binario.version_herramienta_oracle == "12.2.1.4.0"


def test_sonda_propiedades_y_codigo():
    f = _uno(ExtractorBinario(), BINARIOS / "SONDA_FORM.fmb")
    m = next(b for b in f.bloques if b.nombre == "B_MAESTRO")
    assert (m.permite_actualizacion, m.permite_insercion, m.modo_bloqueo, m.registros_visibles) == (False, True, "Immediate", 3)
    assert [(r.nombre, r.borrado, r.coordinacion_diferida, r.coordinacion_automatica) for r in f.relaciones] == [
        ("R_CASCADA", "cascading", True, True), ("R_AISLADA", "isolated", False, False)]
    tipos = {i.nombre: (i.tipo, i.tipo_dato) for i in m.items}
    assert tipos["I_TEXTO"] == ("texto", "Integer") and tipos["I_ARBOL"] == ("otro", "Char") and tipos["I_BEAN"] == ("bean", "Char")
    boton = next(i for i in m.items if i.nombre == "I_BOTON")
    assert boton.triggers[0].codigo.texto == "GO_BLOCK('B_DETALLE');"
    assert {(c.nombre, c.tipo) for c in f.canvas} >= {("CV_VERTICAL", "barra_herramientas")}
    assert [(a.nombre, a.estilo, a.botones) for a in f.alertas][0] == ("AL_NOTA", "Note", ["Uno", "Dos", "Tres"])


def test_pll_igual_que_pld():
    for nombre in ("SINT_LIB", "SINT_LIB2"):
        art, binario = _fusion(SINTETICOS / "pld" / f"{nombre}.pld", BINARIOS / f"{nombre}.pll", ExtractorPld())
        assert _discrepancias(art) == [], nombre
        assert any(n.campo == "librerias_adjuntas" for n in binario.no_extraido)


@pytest.mark.parametrize("nombre", ["MAIN_MENU", "ORDERS", "categories_form", "customers_form", "employees_form", "product_form"])
def test_muestras_reales_igual_que_xml(muestras_bin, muestras_xml, nombre):
    """Precisión contra frmf2xml: solo difieren la versión (la del XML es la del conversor) y lo declarado no_extraido."""
    art, binario = _fusion(muestras_xml / f"{nombre}_fmb.xml", muestras_bin / f"{nombre}.fmb")
    pendientes = {f"{o}.{n.campo.split('.')[1]}" for n in binario.no_extraido if n.campo.startswith("Item.")
                  for o in n.razon.split(": ", 1)[1].split(", ")}
    resto = [
        d for d in _discrepancias(art)
        if d[0] not in ("version_herramienta_oracle", "propiedades.version_modulo")
        and ".".join(d[0].split(".")[-2:]) not in pendientes
    ]
    assert resto == []
    assert len(binario.bloques) == len(art.bloques) and sum(len(t.codigo.texto) for b in binario.bloques for i in b.items for t in i.triggers) > 0


def test_ros_rechaza_otro_formato_y_tolera_truncado():
    with pytest.raises(ValueError, match="no es un binario de Forms"):
        ros.leer(b"PK\x03\x04 no es un fmb")
    datos = (BINARIOS / "SINT_FORM.fmb").read_bytes()
    r = ros.leer(datos[: len(datos) // 2])  # sin el almacén de objetos: no revienta
    assert r.registros == {}


def test_pipeline_fusiona_xml_y_binario(tmp_path):
    entrada = tmp_path / "e"
    entrada.mkdir()
    for f in (SINTETICOS / "SINT_FORM_fmb.xml", BINARIOS / "SINT_FORM.fmb", BINARIOS / "SINT_LIB.pll"):
        (entrada / f.name).write_bytes(f.read_bytes())
    (entrada / "ROTO.fmb").write_bytes(b"ROS.60050" + b"\0" * 100)
    ejec = analizar(entrada, tmp_path / "s", usar_cache=False)
    estados = {r.archivo: r.estado for r in ejec.archivos}
    assert estados == {"ROTO.fmb": "error", "SINT_FORM.fmb": "ok", "SINT_FORM_fmb.xml": "ok", "SINT_LIB.pll": "ok"}
    import json

    indice = json.loads((tmp_path / "s/modelo/indice.json").read_text(encoding="utf-8"))
    form = next(a for a in indice["artefactos"] if a["id"] == "formulario:SINT_FORM")
    assert form["archivos_origen"] == ["SINT_FORM_fmb.xml", "SINT_FORM.fmb"]
    assert form["fuentes_usadas"] == ["xml_oficial", "binario"] and form["confianza"] == "alta"
