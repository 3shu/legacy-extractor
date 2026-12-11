"""Extracción determinista a paquetes de BD (paso 12e)."""

import json
import os
import shutil
import tempfile
from functools import cache
from pathlib import Path

import pytest

from legacy_extractor.cli import main
from legacy_extractor.generacion.paquetes import cargar_bd, extraer, nombre_corto, tipo_plsql, traducir_errores
from legacy_extractor.model import ADAPTADOR_DOCUMENTO
from legacy_extractor.plsql.lexer import tokenizar

RAIZ = Path(__file__).resolve().parents[1]
FIXTURE = RAIZ / "tests" / "fixtures" / "paquetes"
GOLDEN_PKS = RAIZ / "tests" / "golden" / "paquetes" / "LX_SINT_PKG.pks"
GOLDEN_PKB = RAIZ / "tests" / "golden" / "paquetes" / "LX_SINT_PKG.pkb"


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


# --------------------------------------------------------------------------- extraer (fixture SINT_PKG)


@cache
def _salida() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="lx_paq_"))
    shutil.copytree(FIXTURE, tmp / "entrada")
    salida = tmp / "salida"
    assert main(["analizar", "--entrada", str(tmp / "entrada"), "--salida", str(salida)]) == 0
    assert main(["clasificar", str(salida)]) == 0
    assert main(["planificar", str(salida)]) == 0
    return salida


@cache
def _extraccion():
    salida = _salida()
    f = ADAPTADOR_DOCUMENTO.validate_json((salida / "modelo/formulario/SINT_PKG.json").read_text()).artefacto
    plan = json.loads((salida / "plan/SINT_PKG.json").read_text())
    return extraer(f, plan, cargar_bd(salida))


def test_seleccion():
    e = _extraccion().elementos
    assert e["TRIGGER:B01.CANTIDAD.WHEN-VALIDATE-ITEM"] == {"paquete_descartado": "sin_sql"}
    assert e["TRIGGER:B01.NOMBRE.WHEN-VALIDATE-ITEM"] == {"paquete_descartado": "mensaje_sin_raise"}
    assert e["TRIGGER:B01.POST-INSERT"] == {"paquete_descartado": "categoria:variable_global"}
    assert e["TRIGGER:B01.KEY-COMMIT"] == {"paquete_descartado": "categoria:transaccion"}
    assert e["TRIGGER:B01.WHEN-NEW-RECORD-INSTANCE"] == {"paquete_descartado": "llamada:LIB_CLIENTE.ALGO"}
    assert "paquete" in e["TRIGGER:B01.PRE-INSERT"] and e["TRIGGER:B01.PRE-INSERT"]["paquete"]["secuencia"]
    assert "paquete" in e["TRIGGER:B01.CODIGO_PROVEEDOR_ALTERNO.WHEN-VALIDATE-ITEM"]


def test_cargar_bd():
    bd = cargar_bd(_salida())
    assert bd["LX_SEQ"] == "" and "FUNCTION PRECIO" in bd["PKG_LX"].upper() and "LX_PRODUCTOS" not in bd


def test_modos():
    p = {x["item"]: x for x in _extraccion().elementos["TRIGGER:B01.CODIGO.WHEN-VALIDATE-ITEM"]["paquete"]["parametros"]}
    assert (p["B01.CODIGO"]["modo"], p["B01.PRECIO"]["modo"], p["B01.TOTAL"]["modo"]) == ("IN OUT", "IN OUT", "IN OUT")
    assert len(p) == 3  # :B01.TOTAL leído y escrito: un solo parámetro
    assert {k: p["B01.CODIGO"][k] for k in ("nombre", "tipo", "tabla", "columna")} == \
        {"nombre": "p_codigo", "tipo": "NUMBER", "tabla": "LX_PRODUCTOS", "columna": "CODIGO"}


def test_unidad_privada_y_llamada_local():
    x = _extraccion()
    assert "paquete" in x.elementos["TRIGGER:B01.PRECIO.WHEN-VALIDATE-ITEM"]
    assert x.elementos["UNIDAD:CALCULAR_DESCUENTO"]["paquete"]["privada"]
    assert "CALCULAR_DESCUENTO" not in x.pks and "PROCEDURE CALCULAR_DESCUENTO" in x.pkb.upper()


def test_declare_pasa_a_is():
    pkb = _extraccion().pkb
    assert "DECLARE" not in pkb.upper() and "v_lx_mensaje VARCHAR2(4000);" in pkb
    assert not any(t.tipo == "bind" for t in tokenizar(pkb)) and "FORM_TRIGGER_FAILURE" not in pkb.upper()


def test_origen_y_longitud():
    x = _extraccion()
    assert x.pkb.count("-- Origen: ") == sum("paquete" in v for v in x.elementos.values())
    assert all(len(v["paquete"]["procedimiento"]) <= 30 for v in x.elementos.values() if "paquete" in v)


def test_golden():
    x = _extraccion()
    if os.environ.get("LX_ACTUALIZAR_GOLDEN"):
        GOLDEN_PKS.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN_PKS.write_text(x.pks)
        GOLDEN_PKB.write_text(x.pkb)
    assert (x.pks, x.pkb) == (GOLDEN_PKS.read_text(), GOLDEN_PKB.read_text())


def test_colision_con_paquete_distinto():
    salida = _salida()
    f = ADAPTADOR_DOCUMENTO.validate_json((salida / "modelo/formulario/SINT_PKG.json").read_text()).artefacto
    plan = json.loads((salida / "plan/SINT_PKG.json").read_text())
    bd = cargar_bd(salida)
    igual = extraer(f, plan, bd | {"LX_SINT_PKG": _extraccion().pks.replace("CREATE OR REPLACE ", "").rstrip("/\n ")})
    assert igual.pks == _extraccion().pks and not igual.avisos
    otro = extraer(f, plan, bd | {"LX_SINT_PKG": "PACKAGE lx_sint_pkg AS END;"})
    assert otro.pks is None and otro.pkb is None and not any("paquete" in v for v in otro.elementos.values())
    assert otro.avisos == ["LX_SINT_PKG ya existe en la BD con otro contenido: no se genera"]


# --------------------------------------------------------------------------- compilación en vivo


def _conexion_admin(esquema: str):
    """SYSTEM de la BD local (docker/) con el esquema de trabajo como CURRENT_SCHEMA; skip si no responde."""
    import oracledb

    from sombra.lx_sombra import cargar_env

    cargar_env()
    if not os.environ.get("LX_DB_ADMIN_PASSWORD"):
        pytest.skip("LX_DB_ADMIN_PASSWORD no está definida (.env): sin BD local")
    try:
        con = oracledb.connect(user="system", password=os.environ["LX_DB_ADMIN_PASSWORD"],
                               dsn=os.environ.get("LX_SOMBRA_DSN", "localhost:1522/FREEPDB1"))
    except oracledb.Error as e:
        pytest.skip(f"lx-oracle no responde ({e}): levantar docker/compose.yaml")
    con.cursor().execute(f"ALTER SESSION SET CURRENT_SCHEMA = {esquema}")
    return con


# Objetos mínimos del fixture (los de tests/fixtures/paquetes/bd/LX_SINT_PKG.lxbd.json).
OBJETOS_FIXTURE = [
    "CREATE TABLE lx_productos (codigo NUMBER PRIMARY KEY, precio NUMBER, total NUMBER, cantidad NUMBER,"
    " nombre VARCHAR2(40), codigo_proveedor_alterno NUMBER)",
    "CREATE SEQUENCE lx_seq",
    "CREATE OR REPLACE PACKAGE pkg_lx AS\n  FUNCTION precio(p_codigo NUMBER) RETURN NUMBER;\nEND pkg_lx;",
    "CREATE OR REPLACE PACKAGE BODY pkg_lx AS\n  FUNCTION precio(p_codigo NUMBER) RETURN NUMBER IS\n    v NUMBER;\n"
    "  BEGIN\n    SELECT precio * 2 INTO v FROM lx_productos WHERE codigo = p_codigo;\n    RETURN v;\n  END precio;\nEND pkg_lx;",
]


def preparar_lx_sint(cur) -> None:
    for sql in OBJETOS_FIXTURE:
        try:
            cur.execute(sql)
        except Exception as e:  # ORA-00955: ya existe
            if "ORA-00955" not in str(e):
                raise


def test_compila_en_lx_oracle():
    con = _conexion_admin("LX_SINT")
    cur = con.cursor()
    try:
        preparar_lx_sint(cur)
        x = _extraccion()
        for texto in (x.pks, x.pkb):
            cur.execute(texto.rstrip().removesuffix("/").rstrip())
        cur.execute("SELECT type, line, text FROM all_errors WHERE owner = 'LX_SINT' AND name = 'LX_SINT_PKG' ORDER BY 1, 2")
        assert cur.fetchall() == []
    finally:  # LX_SINT vuelve a las semillas: test_bd_viva_coincide_con_fixtures lo compara con el fixture
        for sql in ("DROP PACKAGE lx_sint_pkg", "DROP PACKAGE pkg_lx", "DROP SEQUENCE lx_seq", "DROP TABLE lx_productos PURGE"):
            try:
                cur.execute(sql)
            except Exception as e:  # ORA-04043 / ORA-02289 / ORA-00942: no existe
                if not any(c in str(e) for c in ("ORA-04043", "ORA-02289", "ORA-00942")):
                    raise


def test_return_goto_exit_cortan_el_mensaje():
    assert traducir_errores("MESSAGE('a'); IF x THEN RETURN; END IF; RAISE FORM_TRIGGER_FAILURE;") is None
    assert traducir_errores("MESSAGE('a'); RETURN; RAISE FORM_TRIGGER_FAILURE;") is None
    assert traducir_errores("LOOP MESSAGE('a'); EXIT; RAISE FORM_TRIGGER_FAILURE; END LOOP;") is None
    assert traducir_errores("MESSAGE('a'); GOTO fin; RAISE FORM_TRIGGER_FAILURE;") is None


def test_escritura_condicional_conserva_el_item():
    # Forms conserva el valor del ítem si la escritura no ocurre: toda escritura es IN OUT, nunca OUT.
    ps = [p for v in _extraccion().elementos.values() if "paquete" in v for p in v["paquete"]["parametros"]]
    assert ps and all(p["modo"] in ("IN", "IN OUT") for p in ps)
