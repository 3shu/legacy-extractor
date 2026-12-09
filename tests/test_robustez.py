"""Robustez de extremo a extremo con los extractores reales (paso 9): entradas vacías, dañadas,
ajenas, en latin1/cp1252, con fin de línea de Windows, rutas con espacios/acentos y enlaces rotos."""

import json
import os
from pathlib import Path

import pytest

from legacy_extractor.cli import main
from legacy_extractor.extractors.forms_xml import ExtractorFormsXml
from legacy_extractor.pipeline import analizar

SINT = Path(__file__).parent / "fixtures" / "sinteticos"


@pytest.fixture
def entrada_sucia(tmp_path: Path) -> Path:
    e = tmp_path / "entrada"
    anidada = e / "carpeta con espacio" / "ñandú"
    anidada.mkdir(parents=True)
    for nombre in ["VACIO.fmb", "VACIO.mmb", "VACIO.olb", "VACIO.pll", "VACIO.pld", "VACIO_fmb.xml",
                   "VACIO.lxbd.json", "VACIO.rdf"]:
        (e / nombre).write_bytes(b"")
    (e / "BASURA.fmb").write_bytes(bytes(range(256)) * 20)
    (e / "TRUNCADO.fmb").write_bytes((SINT / "binarios" / "SINT_FORM.fmb").read_bytes()[:3000])
    (e / "ROTO.lxbd.json").write_text('{"no": "valido"', encoding="utf-8")
    (e / "AJENO.lxbd.json").write_text('{"formato": "otro"}', encoding="utf-8")
    (e / "AJENO.xml").write_text("<otra/>", encoding="utf-8")
    (anidada / "SINT_FORM_fmb.xml").write_bytes((SINT / "SINT_FORM_fmb.xml").read_bytes())
    # Menú en cp1252 declarado UTF-8 (NLS_LANG mal puesto) y reporte truncado.
    (e / "MENU_CP1252_mmb.xml").write_bytes((SINT / "SINT_MENU_mmb.xml").read_text(encoding="utf-8").encode("cp1252"))
    (e / "REP_TRUNCADO.xml").write_bytes((SINT / "reportes" / "SINT_REP.xml").read_bytes()[:1500])
    # .pld de Windows: CRLF, cp1252 y ruta fija en CALL_FORM.
    (e / "carpeta con espacio" / "WIN.pld").write_bytes(
        "PROCEDURE p IS\r\nBEGIN\r\n  CALL_FORM('C:\\Program Files\\App\\CLIENTES.fmx');\r\n  v := 'año';\r\nEND;\r\n".encode("cp1252"))
    os.symlink(e / "no_existe.fmb", e / "ENLACE_ROTO.fmb")
    return e


def test_entrada_sucia_no_detiene_y_registra(entrada_sucia, tmp_path):
    s = tmp_path / "salida"
    ejec = analizar(entrada_sucia, s)
    estados = {r.archivo: (r.estado, r.mensaje or "") for r in ejec.archivos}
    errores = {k for k, (e, _) in estados.items() if e == "error"}
    assert errores == {"BASURA.fmb", "TRUNCADO.fmb", "ROTO.lxbd.json", "AJENO.lxbd.json", "ENLACE_ROTO.fmb",
                       "VACIO.fmb", "VACIO.mmb", "VACIO.olb", "VACIO.pll", "VACIO.pld", "VACIO_fmb.xml", "VACIO.lxbd.json"}
    assert all("archivo vacío" in estados[k][1] for k in errores if k.startswith("VACIO"))
    assert {k for k, (e, _) in estados.items() if e == "sin_extractor"} == {"VACIO.rdf", "AJENO.xml"}
    assert {k for k, (e, _) in estados.items() if e == "ok"} == {
        "carpeta con espacio/ñandú/SINT_FORM_fmb.xml", "carpeta con espacio/WIN.pld", "MENU_CP1252_mmb.xml", "REP_TRUNCADO.xml"}

    modelo = s / "modelo"
    menu = json.loads((modelo / "menu" / "SINT_MENU.json").read_text(encoding="utf-8"))["artefacto"]
    assert menu["confianza"] == "media" and [n["campo"] for n in menu["no_extraido"]] == ["codificacion"]
    assert "ó" in json.dumps(menu, ensure_ascii=False), "el acento debe leerse bien desde cp1252"
    rep = json.loads((modelo / "reporte" / "SINT_REP.json").read_text(encoding="utf-8"))["artefacto"]
    assert rep["confianza"] == "media" and rep["no_extraido"][-1]["campo"] == "xml"
    win = json.loads((modelo / "libreria" / "WIN.json").read_text(encoding="utf-8"))["artefacto"]
    texto = win["unidades_programa"][0]["codigo"]["texto"]
    assert "\r" not in texto and "'año'" in texto
    grafo = json.loads((s / "grafo" / "grafo.json").read_text(encoding="utf-8"))
    assert {"origen": "libreria:WIN", "destino": "formulario:CLIENTES", "tipo": "navega"}.items() <= next(
        a for a in grafo["aristas"] if a["destino"] == "formulario:CLIENTES").items()

    # Segunda ejecución (desde caché) idéntica, y el CLI devuelve 1 porque hubo errores.
    s2 = tmp_path / "salida2"
    assert main(["analizar", "--entrada", str(entrada_sucia), "--salida", str(s2)]) == 1
    assert main(["comparar", str(s), str(s2)]) == 0


def test_xml_cp1252_bien_declarado_es_alta(tmp_path):
    texto = (SINT / "SINT_MENU_mmb.xml").read_text(encoding="utf-8")
    f = tmp_path / "L_mmb.xml"
    f.write_bytes(texto.replace("encoding = 'UTF-8'", "encoding = 'ISO-8859-1'").encode("latin-1"))
    menu = ExtractorFormsXml().extraer(f, f.name, "0")[0]
    assert menu.confianza == "alta" and not menu.no_extraido
