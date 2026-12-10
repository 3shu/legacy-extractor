"""Fase aprender (paso 12f): forma normalizada → firma y caso sintético; proponer y promover candidatos."""

import json
import shutil
from collections import Counter
from pathlib import Path

import pytest
import yaml

from legacy_extractor.cli import main
from legacy_extractor.patrones.catalogo import cargar

from legacy_extractor.patrones.aprender import ErrorPromover, _aplica_a, entrada_sintetica, firma_desde_forma, promover, proponer
from legacy_extractor.patrones.firma import coincidir, compilar, forma

CODIGO = "BEGIN IF :B01.X IS NULL THEN MESSAGE('Falta'); RAISE FORM_TRIGGER_FAILURE; END IF; v := 3; END;"


def test_firma_desde_forma():
    f = firma_desde_forma(forma(CODIGO))
    assert f == ("BEGIN IF {b1:bind} IS NULL THEN MESSAGE ( {s1:cadena} ) ; RAISE FORM_TRIGGER_FAILURE ; "
                 "END IF ; {i1} := {n1:numero} ; END ;")
    assert coincidir(compilar(f), CODIGO)[0] is not None


def test_entrada_sintetica_coincide_y_es_anonima():
    e = entrada_sintetica(forma(CODIGO))
    assert "Falta" not in e and "B01" not in e and ":b1.c1" in e and "'texto1'" in e
    assert coincidir(compilar(firma_desde_forma(forma(CODIGO))), e)[0] is not None
    assert forma(e) == forma(CODIGO)


RAIZ = Path(__file__).resolve().parents[1]


def _caso(tmp_path):
    """SINT_GEN resuelto a mano (B02.ANULAR.WHEN-BUTTON-PRESSED no lo reconoce el catálogo) + copia del catálogo."""
    from test_verificar import _resuelto

    salida, destino = _resuelto(tmp_path)
    catalogo = tmp_path / "patrones"
    shutil.copytree(RAIZ / "patrones", catalogo, ignore=shutil.ignore_patterns("candidatos"))
    return salida, destino, catalogo


def test_proponer(tmp_path):
    salida, destino, catalogo = _caso(tmp_path)
    r = proponer(salida, destino, catalogo)
    assert len(r) == 1 and r[0]["resueltos_a_mano"] == 1 and r[0]["cid"].startswith("c_")
    c = catalogo / "candidatos" / r[0]["cid"]
    y = yaml.safe_load((c / f"{r[0]['cid']}.yaml").read_text(encoding="utf-8"))
    assert y["estado"] == "candidato" and y["destinos"] == {"react": "PENDIENTE", "apex": "PENDIENTE"}
    assert y["aplica_a"] == {"triggers": ["WHEN-BUTTON-PRESSED"], "nivel": ["item"]}
    assert set(y["evidencia"]) == {"formularios", "elementos", "lineas", "resueltos_a_mano"}
    assert json.loads((c / "pruebas/esperado.json").read_text(encoding="utf-8")) == {
        "elemento": "WHEN-BUTTON-PRESSED", "nivel": "item", "patron": f"{r[0]['cid']}@1"}
    texto = "".join(p.read_text(encoding="utf-8") for p in c.rglob("*") if p.is_file())
    assert "B02" not in texto and "ANULAR" not in texto
    assert proponer(salida, destino, catalogo) == r
    assert sorted(p.name for p in (catalogo / "candidatos").iterdir()) == sorted(["LEEME.md", r[0]["cid"]])


def test_trigger_con_nombre_propio_no_sale():
    aplica, omitidos = _aplica_a(Counter({"WHEN-BUTTON-PRESSED": 2, "MI_TRIGGER": 1}), Counter({"item": 3}), Counter())
    assert aplica == {"triggers": ["WHEN-BUTTON-PRESSED"], "nivel": ["item"]} and omitidos
    aplica, omitidos = _aplica_a(Counter(), Counter(), Counter({"funcion": 1}))
    assert aplica == {"unidades": ["funcion"]} and not omitidos


def test_proponer_sin_trazabilidad(tmp_path):
    salida, destino, catalogo = _caso(tmp_path)
    (destino / "MOD_SINT_GEN/TRAZABILIDAD_SINT_GEN.md").unlink()
    assert proponer(salida, destino, catalogo) == []
    assert [p.name for p in (catalogo / "candidatos").iterdir()] == ["LEEME.md"]


def _completar(catalogo: Path, cid: str, id_: str) -> None:
    ruta = catalogo / "candidatos" / cid / f"{cid}.yaml"
    d = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    d.update(id=id_, descripcion="Botón que asigna un ítem", destinos={"react": "Acción del botón", "apex": "Proceso del botón"})
    ruta.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True), encoding="utf-8")


def _arbol(catalogo: Path) -> dict:
    return {str(p.relative_to(catalogo)): p.read_bytes() for p in sorted(catalogo.rglob("*"))
            if p.is_file() and "candidatos" not in p.parts}


def test_promover(tmp_path, capsys):
    salida, destino, catalogo = _caso(tmp_path)
    cid = proponer(salida, destino, catalogo)[0]["cid"]
    antes = _arbol(catalogo)
    with pytest.raises(ErrorPromover, match="PENDIENTE"):
        promover(cid, "base", catalogo)
    assert _arbol(catalogo) == antes
    _completar(catalogo, cid, "valida_obligatorio")
    ruta = promover(cid, "base", catalogo)
    assert ruta == catalogo / "base/aprendidos/valida_obligatorio.yaml"
    y = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    assert (y["estado"], y["version"], "evidencia" in y) == ("verificado", 1, False)
    assert not (catalogo / "candidatos" / cid).exists()
    esperado = json.loads((catalogo / "pruebas/valida_obligatorio/esperado.json").read_text(encoding="utf-8"))
    assert esperado["patron"] == "valida_obligatorio@1"
    assert any(p.id == "valida_obligatorio" for p in cargar(catalogo))
    assert main(["clasificar", str(salida), "--catalogo", str(catalogo)]) == 0
    assert "valida_obligatorio@1" in (salida / "clasificacion/SINT_GEN.json").read_text(encoding="utf-8")


def test_promover_reemplaza_sube_version(tmp_path):
    salida, destino, catalogo = _caso(tmp_path)
    for version in (1, 2):
        cid = proponer(salida, destino, catalogo)[0]["cid"]
        _completar(catalogo, cid, "valida_obligatorio")
        ruta = promover(cid, "base", catalogo)
        assert yaml.safe_load(ruta.read_text(encoding="utf-8"))["version"] == version
    assert len(list(catalogo.rglob("valida_obligatorio.yaml"))) == 1
    assert json.loads((catalogo / "pruebas/valida_obligatorio/esperado.json").read_text())["patron"] == "valida_obligatorio@2"


def test_promover_caso_roto_no_toca_nada(tmp_path):
    salida, destino, catalogo = _caso(tmp_path)
    cid = proponer(salida, destino, catalogo)[0]["cid"]
    _completar(catalogo, cid, "valida_obligatorio")
    (catalogo / "candidatos" / cid / "pruebas/entrada.pls").write_text("BEGIN NULL; NULL; NULL; END;\n", encoding="utf-8")
    antes = _arbol(catalogo)
    with pytest.raises(ErrorPromover, match="entrada.pls"):
        promover(cid, "base", catalogo)
    assert _arbol(catalogo) == antes and (catalogo / "candidatos" / cid).exists()
