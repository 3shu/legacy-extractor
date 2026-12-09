"""Fase planificar (paso 12c) sobre el fixture sintético SINT_GEN: pantallas, filtros de relación, lookups, LOV,
estados por elemento (completos frente a cobertura), configuración del cliente y determinismo."""

import json
import shutil
from pathlib import Path

from legacy_extractor.cli import main
from legacy_extractor.cobertura import elementos
from legacy_extractor.model import ADAPTADOR_DOCUMENTO

RAIZ = Path(__file__).resolve().parents[1]
FIXTURE = RAIZ / "tests" / "fixtures" / "generacion"


def preparar(tmp_path: Path, cliente: Path | None = None) -> Path:
    entrada, salida = tmp_path / "entrada", tmp_path / "salida"
    if not entrada.exists():
        shutil.copytree(FIXTURE, entrada)
        assert main(["analizar", "--entrada", str(entrada), "--salida", str(salida)]) == 0
        assert main(["clasificar", str(salida)]) == 0
    args = ["planificar", str(salida)] + (["--cliente", str(cliente)] if cliente else [])
    assert main(args) == 0
    return salida


def test_plan_maestro_detalle(tmp_path):
    salida = preparar(tmp_path)
    plan = json.loads((salida / "plan/SINT_GEN.json").read_text(encoding="utf-8"))
    assert plan["formato_plan"] == "1" and plan["arquetipo"] == "maestro_detalle" and plan["titulo"] == "Clientes y pólizas"
    b01, b02 = plan["pantallas"]
    assert (b01["tabla"], b02["tabla"]) == ("CLIENTES", "POLIZAS")
    # la relación se vuelve filtro del detalle con la fila elegida del maestro
    assert b02["where"] == "(CODCLI = :b01_codcli)"
    assert b02["filtros"] == [{"param": "b01_codcli", "item": "B01.CODCLI", "fuente": "bloque"}]
    campos = {c["clave"]: c for c in b02["campos"]}
    assert campos["numpol"]["obligatorio"] and campos["numpol"]["longitud"] == 12 and campos["numpol"]["lov"] == "LV_RAMOS"
    assert campos["estado"]["lista"] == [{"etiqueta": "Activa", "valor": "A"}, {"etiqueta": "Anulada", "valor": "N"}]
    assert campos["descramo"]["columna"] is None and not campos["codcli"]["visible"]
    assert campos["numpol"]["tipo_verificado"] == "sin_bd" and campos["numpol"]["bd"] is None
    (lk,) = b02["lookups"]
    assert lk["patron"] == "lookup_descripcion@1" and lk["entradas"] == {"b02_numpol": {"campo": "numpol"}}
    assert lk["salidas"] == {"b02_descramo": "descramo"} and ":B02." not in lk["codigo"]
    (lv,) = b02["lovs"]
    assert lv["consulta"] == "SELECT codramo, descrip FROM ramos ORDER BY 1" and lv["columnas"] == ["CODRAMO", "DESCRIP"]
    # cada id de cobertura tiene un estado; lo no reconocido va a la IA
    modelo = ADAPTADOR_DOCUMENTO.validate_json((salida / "modelo/formulario/SINT_GEN.json").read_text()).artefacto
    assert set(plan["elementos"]) == set(elementos(modelo))
    assert plan["pendientes_ia"] == ["TRIGGER:B02.WHEN-VALIDATE-RECORD"] and plan["pendientes_humano"] == []
    assert plan["elementos"]["TRIGGER:B02.POST-QUERY"]["via"] == "generado"


def test_cliente_y_determinismo(tmp_path, capsys):
    salida = preparar(tmp_path)
    copia = tmp_path / "copia"
    shutil.copytree(salida, copia)
    preparar(tmp_path)
    capsys.readouterr()
    assert main(["comparar", str(copia), str(salida)]) == 0
    assert "Sin diferencias" in capsys.readouterr().out
    # un bloque marcado por el cliente como sin equivalente pasa a decisión humana
    cfg = tmp_path / "config"
    cfg.mkdir()
    (cfg / "generacion.yaml").write_text("bloques_humano:\n  B02: prueba\n", encoding="utf-8")
    plan = json.loads((preparar(tmp_path, cfg) / "plan/SINT_GEN.json").read_text(encoding="utf-8"))
    assert "BLOQUE:B02" in plan["pendientes_humano"] and "TRIGGER:B02.WHEN-VALIDATE-RECORD" in plan["pendientes_humano"]


def test_sin_clasificacion(tmp_path, capsys):
    assert main(["planificar", str(tmp_path)]) == 2
    assert "clasificar" in capsys.readouterr().err
