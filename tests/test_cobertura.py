"""Comando cobertura: todo elemento del formulario o menú aparece en TRAZABILIDAD.md (paso 11)."""

import json
from pathlib import Path

from legacy_extractor.cli import main
from legacy_extractor.cobertura import comparar, elementos, ids_trazabilidad
from legacy_extractor.model import ADAPTADOR_DOCUMENTO

GOLDEN = Path(__file__).parent / "golden" / "sinteticos"
FORM = GOLDEN / "formulario" / "SINT_FORM.json"
MENU = GOLDEN / "menu" / "SINT_MENU.json"


def _cargar(ruta: Path):
    return ADAPTADOR_DOCUMENTO.validate_json(ruta.read_text(encoding="utf-8")).artefacto


def test_elementos_formulario():
    l = elementos(_cargar(FORM))
    assert "TRIGGER:SINT_FORM.WHEN-NEW-FORM-INSTANCE" in l
    assert "TRIGGER:SINIESTROS.POST-QUERY" in l
    assert "BLOQUE:SINIESTROS" in l
    assert "ITEM:SINIESTROS.ESTADO" in l
    assert len(l) == len(set(l))


def test_trigger_con_ejecucion_no_se_colapsa():
    doc = json.loads(FORM.read_text(encoding="utf-8"))
    base = {**doc["artefacto"]["triggers"][0], "nombre": "PRE-INSERT", "codigo": None}
    doc["artefacto"]["triggers"] = [{**base, "ejecucion": "before"}, {**base, "ejecucion": "after"}]
    l = elementos(ADAPTADOR_DOCUMENTO.validate_python(doc).artefacto)
    assert "TRIGGER:SINT_FORM.PRE-INSERT@BEFORE" in l
    assert "TRIGGER:SINT_FORM.PRE-INSERT@AFTER" in l


def test_elementos_menu():
    menu = _cargar(MENU)
    l = elementos(menu)
    esperados = {f"item_menu:{s.nombre}.{i.nombre}".upper() for s in menu.menus for i in s.items}
    assert esperados and esperados <= set(l)


def test_ids_trazabilidad():
    md = "\n".join([
        "| Elemento | Destino |",
        "|---|---|",
        "| `trigger:x.pre-insert` | proceso `p` |",
        "| sin comillas | algo |",
    ])
    assert ids_trazabilidad(md) == {"TRIGGER:X.PRE-INSERT"}


def test_comparar():
    assert comparar(["A", "B"], {"B", "C"}) == (["A"], ["C"])


def _traza(tmp_path: Path, ids) -> Path:
    t = tmp_path / "TRAZABILIDAD.md"
    t.write_text("| Elemento | Destino |\n|---|---|\n" + "".join(f"| `{i}` | x |\n" for i in ids), encoding="utf-8")
    return t


def test_cli_completo(tmp_path, capsys):
    t = _traza(tmp_path, elementos(_cargar(FORM)))
    assert main(["cobertura", str(FORM), str(t)]) == 0
    assert "Faltan (0)" in capsys.readouterr().out


def test_cli_faltan_y_sobran(tmp_path, capsys):
    ids = elementos(_cargar(FORM))[1:] + ["bloque:NO_EXISTE"]
    assert main(["cobertura", str(FORM), str(_traza(tmp_path, ids))]) == 1
    out = capsys.readouterr().out
    assert "Faltan (1)" in out and "Sobran (1)" in out and "BLOQUE:NO_EXISTE" in out


def test_cli_rechaza_libreria(tmp_path, capsys):
    lib = GOLDEN / "libreria" / "SINT_LIB.json"
    assert main(["cobertura", str(lib), str(_traza(tmp_path, []))]) == 2
    assert "cobertura solo admite formularios y menús, no libreria" in capsys.readouterr().err
