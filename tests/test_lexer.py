from legacy_extractor.plsql.lexer import significativos, tokenizar


def _tipos(texto):
    return [(t.tipo, t.texto) for t in significativos(texto)]


def test_comentarios_y_cadenas_no_generan_identificadores():
    toks = significativos("-- CALL_FORM('X')\n/* GO_BLOCK('Y') */ x := 'it''s -- no';")
    assert [t.texto for t in toks if t.tipo == "ident"] == ["x"]
    cadena = next(t for t in toks if t.tipo == "cadena")
    assert cadena.valor == "it's -- no"


def test_q_cadenas_con_delimitadores():
    for texto, valor in [("q'[a ' b]'", "a ' b"), ("Q'{x}'", "x"), ("q'!a'b!'", "a'b"), ("nq'<z>'", "z")]:
        (t,) = significativos(texto)
        assert (t.tipo, t.valor) == ("cadena", valor), texto


def test_binds_de_forms_y_asignacion():
    assert _tipos(":GLOBAL.x := :b1.item;") == [
        ("bind", ":GLOBAL.x"), ("op", ":="), ("bind", ":b1.item"), ("op", ";"),
    ]


def test_rango_for_no_es_decimal():
    assert _tipos("1..10") == [("numero", "1"), ("op", ".."), ("numero", "10")]


def test_linea_y_columna():
    toks = significativos("BEGIN\n  x := 1;\nEND;")
    x = next(t for t in toks if t.texto == "x")
    assert (x.linea, x.columna) == (2, 3)
    assert toks[-2].linea == 3


def test_texto_incompleto_no_lanza_y_reconstruye_el_original():
    for texto in ["x := 'sin cerrar", "/* sin cerrar", "q'[sin cerrar", 'select "a', "ñandú := 1;"]:
        assert "".join(t.texto for t in tokenizar(texto)) == texto
