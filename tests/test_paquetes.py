"""Extracción determinista a paquetes de BD (paso 12e)."""

from legacy_extractor.generacion.paquetes import nombre_corto, tipo_plsql, traducir_errores


def test_nombre_corto():
    assert nombre_corto("lx_orders") == "LX_ORDERS"
    largo = "ORDER_ITEMS_PRODUCT_ID_FK_WHEN_VALIDATE_ITEM"
    c = nombre_corto(largo)
    assert len(c) == 30 and c.startswith(largo[:25] + "_") and c == nombre_corto(largo)


def test_tipo_plsql():
    assert [tipo_plsql(t) for t in ("Number", "DATE", "DateTime", "Char", None)] == [
        "NUMBER", "DATE", "DATE", "VARCHAR2", "VARCHAR2"]


def test_mensaje_y_raise_con_sentencia_en_medio():
    cod = "IF x THEN\n  Message('No se puede');\n  CLOSE c;\n  RAISE Form_Trigger_Failure;\nEND IF;"
    out, usa = traducir_errores(cod)
    assert usa and "v_lx_mensaje := 'No se puede';" in out and "CLOSE c;" in out
    assert "RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje);" in out
    assert "MESSAGE" not in out.upper().replace("V_LX_MENSAJE", "")


def test_when_others():
    out, _ = traducir_errores(
        "BEGIN x; EXCEPTION WHEN OTHERS THEN MESSAGE(SUBSTR(SQLERRM,1,200)); RAISE FORM_TRIGGER_FAILURE; END;")
    assert "v_lx_mensaje := SUBSTR(SQLERRM,1,200);" in out


def test_mensaje_con_dos_argumentos():
    out, _ = traducir_errores("Message('a' || x, NO_ACKNOWLEDGE); RAISE form_trigger_failure;")
    assert out.startswith("v_lx_mensaje := 'a' || x;")


def test_raise_sin_mensaje():
    out, usa = traducir_errores("RAISE FORM_TRIGGER_FAILURE;")
    assert usa and out.strip() == "RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje);"


def test_mensaje_suelto_descarta():
    assert traducir_errores("MESSAGE('hola');\nx := 1;") is None


def test_mensaje_en_otro_nivel():
    assert traducir_errores("IF a THEN MESSAGE('m'); END IF;\nRAISE FORM_TRIGGER_FAILURE;") is None


def test_mensaje_antes_de_else():
    assert traducir_errores("IF a THEN MESSAGE('m'); ELSE RAISE FORM_TRIGGER_FAILURE; END IF;") is None


def test_mensaje_con_if_anidado_antes_del_raise():
    out, _ = traducir_errores("MESSAGE('m'); IF a THEN x := 1; END IF; RAISE FORM_TRIGGER_FAILURE;")
    assert "RAISE_APPLICATION_ERROR" in out


def test_respeta_cadenas_y_comentarios():
    cod = "-- MESSAGE('no')\nv := 'RAISE FORM_TRIGGER_FAILURE';"
    assert traducir_errores(cod) == (cod, False)
