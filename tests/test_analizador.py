from legacy_extractor.plsql.analyzer import analizar, catalogo, nombre_formulario


def _h(texto, **kw):
    return [(h.categoria, h.simbolo, h.acceso, h.valor) for h in analizar(texto, **kw)]


def test_variables_y_acceso():
    r = _h(":GLOBAL.X := :SYSTEM.CURSOR_ITEM; SELECT a INTO :B.I FROM t; :B.J := NVL(:PARAMETER.P, 0);")
    assert ("variable_global", ":GLOBAL.X", "escritura", None) in r
    assert ("variable_system", ":SYSTEM.CURSOR_ITEM", "lectura", None) in r
    assert ("referencia_item", ":B.I", "escritura", None) in r
    assert ("parametro", ":PARAMETER.P", "lectura", None) in r
    assert ("consulta", "SELECT", None, "T") in r


def test_argumento_de_rutina_externa_no_tiene_acceso_conocido():
    r = _h("pkg.calc(:B.IN_OUT);")
    assert ("llamada", "PKG.CALC", None, None) in r
    assert ("referencia_item", ":B.IN_OUT", None, None) in r


def test_navegacion_normaliza_formulario():
    r = analizar("CALL_FORM('D:\\dp_project\\customers_form.fmx'); OPEN_FORM('/u01/f/COTIZA');")
    assert [(h.simbolo, h.valor, h.riesgo) for h in r] == [
        ("CALL_FORM", "CUSTOMERS_FORM", "medio"), ("OPEN_FORM", "COTIZA", "medio"),
    ]
    assert nombre_formulario("emision.FMB") == "EMISION"


def test_set_property_y_referencias_indirectas():
    r = analizar("SET_ITEM_PROPERTY('B.I', ENABLED, PROPERTY_FALSE); x := NAME_IN('global.ramo'); COPY('1', 'B.J');")
    h = r[0]
    assert (h.categoria, h.propiedad, h.valor, h.argumentos) == ("interfaz_dinamica", "ENABLED", "PROPERTY_FALSE", ["B.I", None, None])
    assert ("variable_global", ":GLOBAL.RAMO", "lectura", "NAME_IN") in [(x.categoria, x.simbolo, x.acceso, x.valor) for x in r]
    assert ("referencia_item", ":B.J", "escritura", "COPY") in [(x.categoria, x.simbolo, x.acceso, x.valor) for x in r]


def test_sql_dinamico_bloqueo_errores_y_alto_riesgo():
    r = _h(
        "EXECUTE IMMEDIATE v_sql; OPEN c FOR v_sql; SELECT 1 INTO x FROM t FOR UPDATE; "
        "HOST('ls'); WEBUTIL_FILE.FILE_OPEN_DIALOG; CREATE_TIMER('T', 100, REPEAT);"
        "EXCEPTION WHEN OTHERS THEN RAISE;"
    )
    cats = [(c, s) for c, s, _, _ in r]
    for esperado in [
        ("sql_dinamico", "EXECUTE IMMEDIATE"), ("sql_dinamico", "OPEN FOR"), ("bloqueo", "FOR UPDATE"),
        ("alto_riesgo", "HOST"), ("alto_riesgo", "WEBUTIL_FILE.FILE_OPEN_DIALOG"), ("alto_riesgo", "CREATE_TIMER"),
        ("control_errores", "WHEN OTHERS"), ("control_errores", "RAISE"),
    ]:
        assert esperado in cats, esperado


def test_llamadas_locales_desconocidas_y_falsos_positivos():
    texto = (
        "DECLARE v NUMBER(10) := 0; message VARCHAR2(10);\n"
        "  PROCEDURE interna IS BEGIN NULL; END;\n"
        "BEGIN\n"
        "  interna; refrescar; mi_rutina(1); v := otra(2); arr(1) := 3;\n"
        "  SELECT post, message INTO v, message FROM t;\n"
        "  IF FORM_SUCCESS THEN NULL; END IF;\n"
        "END interna;"
    )
    r = _h(texto, rutinas_locales=frozenset({"REFRESCAR"}))
    cats = [(c, s) for c, s, _, _ in r]
    assert ("llamada", "INTERNA") in cats and ("llamada", "REFRESCAR") in cats
    assert ("desconocido", "MI_RUTINA") in cats and ("desconocido", "OTRA") in cats
    assert ("control_errores", "FORM_SUCCESS") in cats
    # Columnas con nombre de built-in, tipos, asignación a colección y declaraciones: nada.
    assert not any(s in ("POST", "MESSAGE", "NUMBER", "VARCHAR2", "ARR") for _, s in cats)
    assert cats.count(("llamada", "INTERNA")) == 1


def test_secuencias_y_transacciones():
    r = _h("SELECT s_poliza.NEXTVAL INTO :B.ID FROM dual; COMMIT; FORMS_DDL('COMMIT');")
    assert ("consulta", "SECUENCIA", None, "S_POLIZA") in r
    assert ("transaccion", "COMMIT", None, None) in r
    assert ("sql_dinamico", "FORMS_DDL", None, None) in r


def test_posiciones_y_determinismo():
    texto = "BEGIN\n  GO_BLOCK('X');\nEND;"
    (h,) = analizar(texto)
    assert (h.linea, h.columna, h.argumentos) == (2, 3, ["X"])
    assert analizar(texto) == analizar(texto)


def test_catalogo_valido():
    from legacy_extractor.model import CategoriaHallazgo

    exactos, patrones, _ = catalogo()
    validas = {c.value for c in CategoriaHallazgo}
    for nombre, info in [*exactos.items(), *patrones]:
        assert info["categoria"] in validas, nombre
        assert info.get("riesgo") in (None, "alto", "medio", "bajo"), nombre
        assert nombre == nombre.upper(), nombre


def test_variables_de_paquete():
    spec = """CREATE OR REPLACE PACKAGE p AS
  g_usuario VARCHAR2(30);
  c_max CONSTANT NUMBER := 3;
  e_x EXCEPTION;
  TYPE t IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  CURSOR c (x NUMBER) IS SELECT a FROM t WHERE b = x;
  PRAGMA SERIALLY_REUSABLE;
  PROCEDURE uno (a NUMBER);
  g_ultimo DATE;
END p;"""
    r = [(h.simbolo, h.linea, h.riesgo) for h in analizar(spec) if h.categoria == "estado_paquete"]
    assert r == [("G_USUARIO", 2, "alto"), ("G_ULTIMO", 9, "alto")]
    cuerpo = """PACKAGE BODY p IS
  g_n NUMBER := 0;
  PROCEDURE uno (a NUMBER) IS
    v_local NUMBER;
  BEGIN
    IF a > 0 THEN g_n := g_n + 1; END IF;
  END;
  g_despues NUMBER;
BEGIN
  g_n := 0;
END p;"""
    assert [h.simbolo for h in analizar(cuerpo) if h.categoria == "estado_paquete"] == ["G_N", "G_DESPUES"]
    assert not [h for h in analizar("PROCEDURE x IS v NUMBER; BEGIN NULL; END;") if h.categoria == "estado_paquete"]


def test_usuario_de_sesion_y_tabla_de_insert():
    r = _h("v := USER; INSERT INTO auditoria (usuario) VALUES (SYS_CONTEXT('USERENV', 'SESSION_USER'));")
    assert ("sesion_bd", "USER", None, None) in r and ("sesion_bd", "SYS_CONTEXT", None, None) in r
    assert not [x for x in r if x[0] == "desconocido"]  # AUDITORIA (cols) no es una llamada
