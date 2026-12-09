"""Fase clasificar sobre los fixtures sintéticos de herencia: ids de cobertura, heredados sin doble conteo,
arquetipos, resumen y determinismo."""

import json
import shutil
from pathlib import Path

from legacy_extractor.cli import main
from legacy_extractor.cobertura import elementos
from legacy_extractor.model import ADAPTADOR_DOCUMENTO
from legacy_extractor.patrones.catalogo import cargar
from legacy_extractor.patrones.clasificar import clasificar

RAIZ = Path(__file__).resolve().parents[1]
HERENCIA = RAIZ / "tests" / "fixtures" / "herencia"


def _salida(tmp_path):
    entrada = tmp_path / "entrada"
    shutil.copytree(HERENCIA, entrada)
    assert main(["analizar", "--entrada", str(entrada), "--salida", str(tmp_path / "salida")]) == 0
    return tmp_path / "salida"


def test_clasificar_heredados_y_resumen(tmp_path):
    salida = _salida(tmp_path)
    r = clasificar(salida, cargar(RAIZ / "patrones"))
    padre = json.loads((salida / "clasificacion/PADRE.json").read_text(encoding="utf-8"))
    hijo = json.loads((salida / "clasificacion/HIJO.json").read_text(encoding="utf-8"))
    # los ids son los de cobertura (trigger:/unidad:), y cubren todos los triggers y unidades
    modelo = ADAPTADOR_DOCUMENTO.validate_json((salida / "modelo/formulario/HIJO.json").read_text()).artefacto
    assert set(hijo["elementos"]) == {i for i in elementos(modelo) if i.startswith(("TRIGGER:", "UNIDAD:"))}
    on_error = hijo["elementos"]["TRIGGER:HIJO.ON-ERROR"]
    assert on_error["estado"] == "heredado" and on_error["heredado_de"] == "FORMULARIO:PADRE#TRIGGER:PADRE.ON-ERROR"
    assert on_error["resultado_padre"] == padre["elementos"]["TRIGGER:PADRE.ON-ERROR"]["patron"]
    btn = hijo["elementos"]["TRIGGER:TB_CTRL.BTN_ULTIMO.WHEN-BUTTON-PRESSED"]
    assert btn["resultado_padre"] == padre["elementos"]["TRIGGER:TB_CTRL.BTN_ULTIMO.WHEN-BUTTON-PRESSED"]["patron"]
    assert hijo["elementos"]["UNIDAD:P_COMUN"]["resultado_padre"] == "procedimiento_vacio@1"
    # sobrescrito en el hijo: se clasifica en el hijo
    assert hijo["elementos"]["TRIGGER:HIJO.WHEN-NEW-FORM-INSTANCE"]["patron"] == "acciones_builtin@1"
    # sin doble conteo: solo cuentan los elementos con código propio
    propios = sum(1 for d in (padre, hijo) for e in d["elementos"].values() if e["estado"] in ("reconocido", "no_reconocido"))
    t = r["por_modulo"]["TOTAL"]
    assert t["triggers"]["total"] + t["unidades"]["total"] == propios
    assert padre["arquetipo"] == "otro" and padre["bloques"] == {"TB_CTRL": "control"}
    assert (salida / "clasificacion/RESUMEN.md").read_text(encoding="utf-8").startswith("# Clasificación por patrones")


def test_determinista_y_comparable(tmp_path, capsys):
    salida = _salida(tmp_path)
    assert main(["clasificar", str(salida)]) == 0
    copia = tmp_path / "copia"
    shutil.copytree(salida, copia)
    assert main(["clasificar", str(salida)]) == 0
    capsys.readouterr()
    assert main(["comparar", str(copia), str(salida)]) == 0
    assert "Sin diferencias" in capsys.readouterr().out


def test_catalogo_invalido_detiene_antes(tmp_path, capsys):
    salida = _salida(tmp_path)
    (tmp_path / "cat/base").mkdir(parents=True)
    (tmp_path / "cat/base/malo.yaml").write_text("id: malo\n", encoding="utf-8")
    assert main(["clasificar", str(salida), "--catalogo", str(tmp_path / "cat")]) == 2
    assert "Catálogo inválido" in capsys.readouterr().err
    assert not (salida / "clasificacion").exists()
