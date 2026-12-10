"""Fase aprender (paso 12f): forma normalizada → firma y caso sintético; proponer y promover candidatos."""

from legacy_extractor.patrones.aprender import entrada_sintetica, firma_desde_forma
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
