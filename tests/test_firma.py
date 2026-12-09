"""Motor de firmas (patrones/firma.py) y validación del catálogo (patrones/catalogo.py)."""

import pytest

from legacy_extractor.patrones.catalogo import ErrorCatalogo, cargar
from legacy_extractor.patrones.firma import ErrorFirma, compilar, coincidir, forma


def test_capturas_tipos_y_opcional():
    f = compilar("IF {b:bind} IS NULL THEN {a=LIST_VALUES|DO_KEY} [? ( {arg:cadena} ) ?] ; ELSE NEXT_ITEM ; END IF ;")
    capt, _ = coincidir(f, "if :blk.x is null then do_key('LIST_VALUES'); else next_item; end if;")
    assert capt == {"b": ":blk.x", "a": "do_key", "arg": "'LIST_VALUES'"}
    assert coincidir(f, "IF :B.X IS NULL THEN LIST_VALUES; ELSE NEXT_ITEM; END IF;")[0]["a"] == "LIST_VALUES"
    assert coincidir(f, "IF V IS NULL THEN LIST_VALUES; ELSE NEXT_ITEM; END IF;")[0] is None  # v no es bind


def test_estricta_y_token_mas_lejano():
    f = compilar("IF {b:bind} IS NULL THEN LIST_VALUES ; ELSE NEXT_ITEM ; END IF ;")
    capt, lejos = coincidir(f, "IF :B.X IS NULL THEN LIST_VALUES; ELSE NEXT_ITEM; END IF; NULL;")
    assert capt is None and lejos == 13  # sobra el NULL final: token 14


def test_repeticion_lista_y_retroreferencia():
    g = compilar("[+ {r:rutina} [? ( {args*} ) ?] ; +]")
    assert coincidir(g, "a('x', b(1)); c; d(:x.y);")[0] == {"r": ["a", "c", "d"], "args": ["'x' , b ( 1 )", ":x.y"]}
    assert coincidir(g, "null;")[0] is None  # NULL es palabra clave, no rutina
    assert coincidir(g, "a(select 1 from dual);")[0] is None  # {x*} no admite SQL
    h = compilar("{d:bind} := {o:valor} ; {d:bind} := 1 ;")
    assert coincidir(h, ":a.b := USER; :A.B := 1;")[0] == {"d": ":a.b", "o": "USER"}
    assert coincidir(h, ":a.b := USER; :A.C := 1;")[0] is None


def test_cadenas_distinguen_mayusculas():
    f = compilar("GO_BLOCK ( 'B1' ) ;")
    assert coincidir(f, "go_block('B1');")[0] == {}
    assert coincidir(f, "go_block('b1');")[0] is None


@pytest.mark.parametrize("mala", ["{", "[? x", "{x:raro}", "a ? b", "{x=A B}", ""])
def test_firma_invalida(mala):
    with pytest.raises(ErrorFirma):
        compilar(mala)


def test_forma_sin_nombres_ni_literales():
    assert forma("IF :B1.X = 'Hola' THEN pr_mi_rutina(3); GO_BLOCK('B2'); END IF;") == \
        "IF :B = 'S' THEN ID ( N ) ; GO_BLOCK ( 'S' ) ; END IF ;"


def _patron(carpeta, nombre, texto):
    ruta = carpeta / "base" / f"{nombre}.yaml"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


BUENO = "id: {id}\nversion: 1\nestado: {estado}\ncategoria: mecanico\ndescripcion: x\naplica_a: {{triggers: [KEY-*]}}\nfirma: \"NULL ;\"\n"


def test_catalogo_capas_y_desactivar(tmp_path):
    _patron(tmp_path, "p1", BUENO.format(id="p1", estado="verificado"))
    _patron(tmp_path, "p2", BUENO.format(id="p2", estado="candidato"))
    cli = tmp_path / "cliente"
    (cli / "patrones").mkdir(parents=True)
    (cli / "patrones" / "p1.yaml").write_text(BUENO.format(id="p1", estado="verificado"), encoding="utf-8")
    (cli / "patrones" / "p3.yaml").write_text(BUENO.format(id="p3", estado="verificado"), encoding="utf-8")
    assert [(p.id, p.capa) for p in cargar(tmp_path, cli)] == [("p1", "cliente"), ("p3", "cliente")]
    (cli / "desactivar.yaml").write_text("desactivar: [p3]\n", encoding="utf-8")
    assert [p.id for p in cargar(tmp_path, cli)] == ["p1"]
    (cli / "desactivar.yaml").write_text("desactivar: [nada]\n", encoding="utf-8")
    with pytest.raises(ErrorCatalogo, match="ids desconocidos"):
        cargar(tmp_path, cli)


@pytest.mark.parametrize("cambio, error", [
    (("NULL ;", "{x"), "firma 1"),
    (("estado: verificado", "estado: listo"), "estado"),
    (("version: 1", "version: 1\nextra: 1"), "claves desconocidas"),
    (("firma: \"NULL ;\"", "firma: \"{x} ;\"\nrestricciones: [{item_no_base_datos: \"{y}\"}]"), "no captura"),
])
def test_catalogo_invalido_detiene(tmp_path, cambio, error):
    _patron(tmp_path, "p1", BUENO.format(id="p1", estado="verificado").replace(*cambio))
    with pytest.raises(ErrorCatalogo, match=error):
        cargar(tmp_path)
