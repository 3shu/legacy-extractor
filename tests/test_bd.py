"""Extracción desde la base de datos (paso 6).

Fixtures en tests/fixtures/bd/: instantáneas reales de `db-extraer` contra la BD de docker/
(Oracle Free 23, semillas de AWS + esquema sintético LX_SINT de docker/sql/sinteticos.sql).
Regenerar: levantar docker/compose.yaml y
`legacy-extractor db-extraer --salida tests/fixtures/bd --esquemas LX_SINT,APP_DATA,APEX_SAMPLE`.
"""

import json
import re
from pathlib import Path

import pytest

from legacy_extractor.cli import main
from legacy_extractor.extractors.db import ExtractorBd, credenciales, instantanea, serializar

BD = Path(__file__).parent / "fixtures" / "bd"


def _objetos(esquema="LX_SINT"):
    ruta = BD / f"{esquema}.lxbd.json"
    return {o.id.split(":", 1)[1]: o for o in ExtractorBd().extraer(ruta, ruta.name, "0" * 64)}


def _hallazgos(o, categoria):
    return [h.simbolo for h in o.codigo.hallazgos if h.categoria == categoria]


def test_tablas_columnas_y_restricciones():
    polizas = _objetos()["tabla:LX_SINT.POLIZAS"]
    assert (polizas.esquema, polizas.confianza, polizas.estado) == ("LX_SINT", "alta", "VALID")
    cols = {c.nombre: c for c in polizas.columnas}
    assert (cols["NUMERO"].tipo_dato, cols["NUMERO"].longitud, cols["NUMERO"].nulo) == ("VARCHAR2", 20, False)
    assert (cols["PRIMA"].precision, cols["PRIMA"].escala, cols["PRIMA"].longitud) == (12, 2, None)
    assert cols["CREADO_POR"].valor_defecto == "USER"
    # Los NOT NULL de columna no se repiten como restricciones check.
    assert {(r.nombre, r.tipo) for r in polizas.restricciones} == {
        ("PK_POLIZAS", "pk"), ("FK_POLIZAS_CLIENTE", "fk"), ("CK_POLIZAS_ESTADO", "check"),
    }
    fk = next(r for r in polizas.restricciones if r.tipo == "fk")
    assert (fk.columnas, fk.tabla_referenciada, fk.columnas_referenciadas, fk.regla_borrado) == (
        ["CLIENTE_ID"], "CLIENTES", ["CLIENTE_ID"], "CASCADE",
    )


def test_codigo_triggers_y_estado_de_paquete():
    o = _objetos()
    aud = o["trigger:LX_SINT.TRG_POLIZAS_AUD"]
    assert aud.tabla_trigger == "POLIZAS"
    assert aud.propiedades == {"momento": "AFTER EACH ROW", "evento": "INSERT OR UPDATE OR DELETE", "objeto_base": "TABLE", "habilitado": "true"}
    assert _hallazgos(aud, "sesion_bd") == ["USER", "SYS_CONTEXT"]
    assert _hallazgos(aud, "referencia_item") == []  # :NEW/:OLD no son ítems de Forms
    assert o["trigger:LX_SINT.TRG_POLIZAS_BI"].propiedades["condicion"] == "new.poliza_id IS NULL"
    assert _hallazgos(o["paquete:LX_SINT.PKG_SESION"], "estado_paquete") == ["G_USUARIO"]
    assert _hallazgos(o["cuerpo_paquete:LX_SINT.PKG_SESION"], "estado_paquete") == ["G_CONTADOR", "G_IDS"]
    anular = o["procedimiento:LX_SINT.PRC_ANULAR_POLIZA"]
    assert {"DBMS_LOCK.REQUEST", "FOR UPDATE"} <= set(_hallazgos(anular, "bloqueo"))
    assert "PKG_SESION.INICIAR" in _hallazgos(anular, "llamada")
    assert [(d.tipo, d.nombre) for d in anular.dependencias if d.esquema == "LX_SINT"] == [("PACKAGE", "PKG_SESION"), ("TABLE", "POLIZAS")]


def test_envuelto_invalido_secuencia_sinonimo():
    o = _objetos()
    env = o["procedimiento:LX_SINT.PRC_ENVUELTO"]
    assert (env.codigo, env.confianza, env.propiedades["envuelto"]) == (None, "media", "si")
    assert env.no_extraido[0].campo == "codigo"
    assert o["funcion:LX_SINT.FNC_INVALIDA"].estado == "INVALID"
    assert o["secuencia:LX_SINT.SEQ_POLIZAS"].propiedades["maximo"] == "9" * 28  # sin pérdida de precisión
    assert o["sinonimo:LX_SINT.CLI"].propiedades == {"objetivo": "CLIENTES"}
    vista = o["vista:LX_SINT.V_POLIZAS_VIGENTES"]
    assert [c.nombre for c in vista.columnas] == ["POLIZA_ID", "NUMERO", "NOMBRE"] and "consulta" in {h.categoria for h in vista.codigo.hallazgos}


def test_semillas_aws_sin_desconocidos():
    for esquema in ("APP_DATA", "APEX_SAMPLE"):
        for o in _objetos(esquema).values():
            assert o.confianza == "alta", o.id
            assert not (o.codigo and _hallazgos(o, "desconocido")), o.id


def test_instantanea_invalida_falla(tmp_path):
    ruta = tmp_path / "X.lxbd.json"
    ruta.write_text(json.dumps({"formato": "otro"}), encoding="utf-8")
    with pytest.raises(ValueError):
        ExtractorBd().extraer(ruta, ruta.name, "0" * 64)


def test_db_extraer_sin_credenciales(tmp_path, monkeypatch, capsys):
    for k in ("LX_DB_USER", "LX_DB_PASSWORD", "LX_DB_DSN"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.chdir(tmp_path)  # sin .env
    assert main(["db-extraer", "--salida", str(tmp_path / "bd"), "--esquemas", "X"]) == 2
    assert "LX_DB_USER" in capsys.readouterr().err


_NOMBRES = ("object_name", "name", "table_name", "sequence_name", "trigger_name", "view_name", "synonym_name")


def test_bd_viva_coincide_con_fixtures(monkeypatch):
    """Con la BD de docker/ levantada: la instantánea en vivo es idéntica byte a byte a los fixtures."""
    oracledb = pytest.importorskip("oracledb")
    monkeypatch.chdir(Path(__file__).parents[1])  # .env de la raíz del proyecto
    try:
        usuario, clave, dsn = credenciales()
        con = oracledb.connect(user=usuario, password=clave, dsn=dsn)
    except (RuntimeError, oracledb.Error) as e:
        pytest.skip(f"BD de pruebas no disponible (docker/compose.yaml): {e}")
    oracledb.defaults.fetch_decimals = True
    with con:
        for f in sorted(BD.glob("*.lxbd.json")):
            datos = instantanea(con, f.name.split(".")[0])
            # Las migraciones crean MOD_* (paquetes APEX) y LX_* (paquetes extraídos, paso 12e); las semillas, nunca.
            for clave, filas in datos.items():
                if isinstance(filas, list):
                    datos[clave] = [x for x in filas if not any(
                        str(x.get(c, "")).startswith(("MOD_", "LX_")) for c in _NOMBRES)]
            # Los nombres SYS_Cnnn los genera Oracle al crear la BD: cambian cada vez que se recrea el contenedor.
            sys_c = lambda t: re.sub(r"SYS_C\d+", "SYS_C#", t)  # noqa: E731
            assert sys_c(serializar(datos)) == sys_c(f.read_text(encoding="utf-8")), f.name
