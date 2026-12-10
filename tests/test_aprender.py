"""Fase aprender (paso 12f): forma normalizada → firma y caso sintético; proponer y promover candidatos."""

import json
import shutil
from collections import Counter
from pathlib import Path

import yaml

from legacy_extractor.patrones.aprender import _aplica_a, entrada_sintetica, firma_desde_forma, proponer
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
