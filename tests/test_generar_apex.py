"""Fase generar --destino apex: páginas APEXlang (listado + modal), paquete manual intocable, trazabilidad con
cobertura 0/0, lo no cubierto como tarea para la IA e idempotencia. `apex validate` real en test_apex_validate."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from legacy_extractor.cli import main
from legacy_extractor.generacion.comun import ErrorGenerar
from legacy_extractor.generacion.emisores import apex
from test_planificar import preparar

RAIZ = Path(__file__).resolve().parents[1]
PLANTILLA = RAIZ / "apex" / "plantillas" / "aplicacion"
SQLCL = Path(os.environ.get("LX_SQLCL", "/Users/3shumac/Documents/apps/oracle/sqlcl/bin/sql"))


def _app(tmp_path: Path) -> Path:
    destino = tmp_path / "apex"
    shutil.copytree(PLANTILLA, destino / "aplicacion")
    return destino


def _generar(salida: Path, destino: Path, objetivo="MOD_SINT_GEN") -> None:
    assert main(["generar", str(salida), objetivo, "--destino", "apex", "--destino-dir", str(destino)]) == 0


def _arbol(d: Path) -> dict:
    return {str(p.relative_to(d)): p.read_bytes() for p in sorted(d.rglob("*")) if p.is_file()}


def _paginas(destino: Path) -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted((destino / "aplicacion/pages").glob("p0[1-8]*.apx"))}


def test_generar_apex(tmp_path, capsys):
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _generar(salida, destino)
    pags = _paginas(destino)
    # B01 (maestro): listado 1000 + modal 1001; B02 (detalle de B01): solo modal 1003, su listado va en la 1001
    assert set(pags) == {"p01000-mod-sint-gen-sint-gen-b01.apx", "p01001-mod-sint-gen-sint-gen-b01-registro.apx",
                         "p01003-mod-sint-gen-sint-gen-b02-registro.apx"}
    listado = pags["p01000-mod-sint-gen-sint-gen-b01.apx"]
    assert "type: interactiveReport" in listado and "rowRangesXToYOfZ" in listado and "FROM CLIENTES" in listado
    assert "ORDER BY CODCLI" in listado and "page: 1001" in listado
    modal = pags["p01001-mod-sint-gen-sint-gen-b01-registro.apx"]
    for gancho in ("mod_sint_gen_sint_gen_manual_pkg.al_cargar('B01')", "mod_sint_gen_sint_gen_manual_pkg.validar('B01')",
                   "mod_sint_gen_sint_gen_manual_pkg.antes_de_guardar('B01', :REQUEST)",
                   "mod_sint_gen_sint_gen_manual_pkg.despues_de_guardar('B01', :REQUEST)"):
        assert gancho in modal, gancho
    assert "column: ROWID" in modal and "dataType: rowid" in modal
    # detalle en la modal del maestro, filtrado por el ítem del maestro
    assert "FROM POLIZAS WHERE (CODCLI = :P1001_CODCLI)" in modal and "page: 1003" in modal
    detalle = pags["p01003-mod-sint-gen-sint-gen-b02-registro.apx"]
    assert "lov: @mod-sint-gen-sint-gen-lv-ramos" in detalle and "P1003_DESCRAMO" not in detalle
    assert (destino / "aplicacion/shared-components/lovs/mod-sint-gen-sint-gen-lv-ramos.apx").is_file()
    menu = (destino / "aplicacion/shared-components/lists/navigation-menu.apx").read_text(encoding="utf-8")
    assert "page: 1000" in menu and "entry home (" in menu
    pkg = (destino / "MOD_SINT_GEN/sql/mod_sint_gen_sint_gen_manual_pkg.sql").read_text(encoding="utf-8")
    assert "procedure antes_de_guardar(p_bloque varchar2, p_operacion varchar2)" in pkg
    docs = destino / "MOD_SINT_GEN/generado"
    tareas = {t["id"]: t for t in json.loads((docs / "TAREAS_IA.json").read_text(encoding="utf-8"))["tareas"]}
    assert "sin generador en destino apex" in tareas["TRIGGER:B02.POST-QUERY"]["razon"]
    assert tareas["TRIGGER:B02.POST-QUERY"]["destino"] == {"sql": "MOD_SINT_GEN/sql/mod_sint_gen_sint_gen_manual_pkg.sql"}
    assert "TRIGGER:B02.WHEN-VALIDATE-RECORD" in tareas and "ITEM:B02.DESCRAMO" in tareas
    capsys.readouterr()
    assert main(["cobertura", str(salida / "modelo/formulario/SINT_GEN.json"), str(docs / "TRAZABILIDAD_SINT_GEN.md")]) == 0
    assert "Faltan (0)" in capsys.readouterr().out


def test_apex_idempotente_y_manual_intocable(tmp_path):
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _generar(salida, destino)
    pkg = destino / "MOD_SINT_GEN/sql/mod_sint_gen_sint_gen_manual_pkg.sql"
    pkg.write_text(pkg.read_text(encoding="utf-8") + "-- Origen: TRIGGER:B02.WHEN-VALIDATE-RECORD (a mano)\n", encoding="utf-8")
    manual = destino / "aplicacion/pages/p01050-mod-sint-gen-anular.apx"
    manual.write_text("page 1050 (\n)\n", encoding="utf-8")
    antes = _arbol(destino)
    _generar(salida, destino)
    _generar(salida, destino, "SINT_GEN")  # por formulario: mismo resultado
    assert _arbol(destino) == antes
    # una página generada que el plan ya no produce (huérfana del manifiesto anterior) se borra
    m = destino / "MOD_SINT_GEN/generado/manifiesto_generado.json"
    datos = json.loads(m.read_text(encoding="utf-8"))
    vieja = "pages/p01009-mod-sint-gen-sint-gen-viejo.apx"
    (destino / "aplicacion" / vieja).write_text("page 1009 (\n)\n", encoding="utf-8")
    datos["formularios"][0]["archivos"].append(vieja)
    m.write_text(json.dumps(datos), encoding="utf-8")
    _generar(salida, destino)
    assert not (destino / "aplicacion" / vieja).exists()
    assert "(a mano)" in pkg.read_text(encoding="utf-8") and manual.is_file()


def test_identificadores_apex(tmp_path):
    salida, destino = preparar(tmp_path), _app(tmp_path)
    plan = salida / "plan/SINT_GEN.json"
    p = json.loads(plan.read_text(encoding="utf-8"))
    p["pantallas"][0]["campos"][1]["item"] = "B01.NOM$bre#X"
    plan.write_text(json.dumps(p), encoding="utf-8")
    _generar(salida, destino)
    todo = "\n".join(q.read_text(encoding="utf-8") for q in sorted((destino / "aplicacion").rglob("*.apx")))
    for a in re.findall(r"^\s*alias: (.+)$", todo, re.M):
        assert re.fullmatch(r"[A-Z0-9_-]+", a), a
    for i in re.findall(r"pageItem (\S+) \(", todo):
        assert re.fullmatch(r"P\d+_[A-Z0-9_]+", i), i
    ids = re.findall(r"(?:executionMappingIdentifier|savedReportMappingIdentifier): (\d+)", todo)
    assert len(ids) == len(set(ids))


def test_pagina_base_desborda(tmp_path):
    salida, destino = preparar(tmp_path), _app(tmp_path)
    base = json.loads((salida / "plan/SINT_GEN.json").read_text(encoding="utf-8"))
    for k in range(91):  # 91 módulos que van antes de MOD_SINT_GEN en orden alfabético
        (salida / f"plan/A{k:03d}.json").write_text(json.dumps({**base, "formulario": f"A{k:03d}", "modulo": f"A{k:03d}"}),
                                                     encoding="utf-8")
    with pytest.raises(ErrorGenerar, match="9800"):
        apex.generar(salida, "MOD_SINT_GEN", destino)


def test_cabecera_no_editar(tmp_path):
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _generar(salida, destino)
    for nombre, texto in _paginas(destino).items():
        assert "NO EDITAR" in texto, nombre


def test_sin_app(tmp_path):
    salida = preparar(tmp_path)
    with pytest.raises(ErrorGenerar, match="apex/plantillas/aplicacion/"):
        apex.generar(salida, "MOD_SINT_GEN", tmp_path / "vacio")


def test_apex_validate(tmp_path):
    """`apex validate` de SQLcl sobre la app generada (se omite sin SQLcl)."""
    if not SQLCL.is_file():
        pytest.skip(f"SQLcl no está en {SQLCL} (defina LX_SQLCL)")
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _generar(salida, destino)
    r = subprocess.run([str(SQLCL), "-S", "/nolog"], input="apex validate -input aplicacion\nexit\n", text=True,
                       capture_output=True, cwd=destino, timeout=300)
    salida_sql = r.stdout + r.stderr
    assert "Validation successful" in salida_sql, salida_sql[-3000:]


# --- Revisión final (2026-12-10) ---------------------------------------------------------------------------------

def _numeros(destino: Path) -> list[int]:
    return [int(p.name[1:6]) for p in (destino / "aplicacion/pages").glob("p*.apx")]


def _plan_extra(salida: Path, formulario: str, modulo: str) -> None:
    """Otro plan (copia de SINT_GEN) con su modelo, para simular un formulario o módulo nuevo."""
    p = json.loads((salida / "plan/SINT_GEN.json").read_text(encoding="utf-8"))
    (salida / f"plan/{formulario}.json").write_text(json.dumps({**p, "formulario": formulario, "modulo": modulo}),
                                                    encoding="utf-8")
    shutil.copyfile(salida / "modelo/formulario/SINT_GEN.json", salida / f"modelo/formulario/{formulario}.json")


def test_numeros_estables_con_modulo_nuevo(tmp_path):
    """Un módulo nuevo que va antes en orden alfabético no mueve ni pisa las páginas ya generadas."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _generar(salida, destino)
    antes = {p.name for p in (destino / "aplicacion/pages").glob("p01*.apx")}
    _plan_extra(salida, "AAA", "MOD_AAA")
    _generar(salida, destino, "MOD_AAA")
    _generar(salida, destino)
    assert antes <= {p.name for p in (destino / "aplicacion/pages").glob("p*.apx")}
    assert len(_numeros(destino)) == len(set(_numeros(destino)))


def test_numeros_estables_con_formulario_nuevo(tmp_path):
    """Un formulario nuevo del mismo módulo que va antes no renumera los existentes."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _generar(salida, destino)
    antes = {p.name for p in (destino / "aplicacion/pages").glob("p01*.apx")}
    _plan_extra(salida, "AAA_GEN", "MOD_SINT_GEN")
    _generar(salida, destino, "AAA_GEN")
    assert antes <= {p.name for p in (destino / "aplicacion/pages").glob("p*.apx")}
    assert len(_numeros(destino)) == len(set(_numeros(destino)))


def test_lov_con_espacio_de_nombres(tmp_path):
    """Dos formularios con una LOV del mismo nombre no comparten archivo."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _plan_extra(salida, "OTRO_GEN", "MOD_SINT_GEN")
    _generar(salida, destino)
    lovs = sorted(p.name for p in (destino / "aplicacion/shared-components/lovs").glob("*lv-ramos*.apx"))
    assert lovs == ["mod-sint-gen-otro-gen-lv-ramos.apx", "mod-sint-gen-sint-gen-lv-ramos.apx"]


def _filas(destino: Path, form="SINT_GEN") -> dict[str, str]:
    t = (destino / f"MOD_SINT_GEN/generado/TRAZABILIDAD_{form}.md").read_text(encoding="utf-8")
    return {m.group(1): linea for linea in t.splitlines() if (m := re.match(r"\| `([^`]+)`", linea))}


def test_detalle_no_generado_arrastra_sus_triggers(tmp_path):
    """Si B02 no se genera (filtro de pantalla), nada de B02 queda como generado."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    plan = salida / "plan/SINT_GEN.json"
    p = json.loads(plan.read_text(encoding="utf-8"))
    p["pantallas"][1]["filtros"][0]["fuente"] = "pantalla"
    p["elementos"]["TRIGGER:B02.KEY-NXTBLK"] = {"via": "generado", "destino": "navegación estándar: listado paginado + modal",
                                               "patron": "acciones_builtin@1"}
    p["elementos"]["TRIGGER:B01.ON-POPULATE-DETAILS"] = {"via": "generado", "destino": "maestro-detalle",
                                                        "patron": "relacion_poblar_detalles@1"}
    plan.write_text(json.dumps(p), encoding="utf-8")
    _generar(salida, destino)
    for id_, fila in _filas(destino).items():
        if "B02" in id_ or "POPULATE" in id_:
            assert "| generado" not in fila, fila


def test_lov_en_campo_sin_columna_no_se_genera(tmp_path):
    salida, destino = preparar(tmp_path), _app(tmp_path)
    plan = salida / "plan/SINT_GEN.json"
    p = json.loads(plan.read_text(encoding="utf-8"))
    campos = {c["item"]: c for c in p["pantallas"][1]["campos"]}
    campos["B02.NUMPOL"]["lov"], campos["B02.DESCRAMO"]["lov"] = None, "LV_RAMOS"
    plan.write_text(json.dumps(p), encoding="utf-8")
    _generar(salida, destino)
    f = _filas(destino)
    assert "pendiente-ia" in f["LOV:LV_RAMOS"] and "pendiente-ia" in f["GRUPO_REGISTROS:RG_RAMOS"]
    assert not list((destino / "aplicacion/shared-components/lovs").glob("*lv-ramos*"))


def test_item_duplicado_de_columna(tmp_path):
    """Un segundo ítem sobre la misma columna no se genera dos veces: va a la IA, y un filtro sobre él no rompe."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    plan = salida / "plan/SINT_GEN.json"
    p = json.loads(plan.read_text(encoding="utf-8"))
    dup = {**p["pantallas"][0]["campos"][0], "item": "B01.CODCLI2", "clave": "codcli2"}
    p["pantallas"][0]["campos"].append(dup)
    p["elementos"]["ITEM:B01.CODCLI2"] = {"via": "generado", "destino": "campo del listado y del modal"}
    p["pantallas"][1]["filtros"][0]["item"] = "B01.CODCLI2"
    plan.write_text(json.dumps(p), encoding="utf-8")
    _generar(salida, destino)
    assert "pendiente-ia" in _filas(destino)["ITEM:B01.CODCLI2"]


def test_tareas_heredadas_iguales_por_formulario(tmp_path):
    """Dos formularios que heredan del mismo padre: generar uno solo no pierde el `tambien_en` del otro."""
    from test_planificar import RAIZ as R

    salida = preparar(tmp_path, fixture=R / "tests/fixtures/herencia")
    for f in ("HIJO", "PADRE"):
        ruta = salida / f"plan/{f}.json"
        ruta.write_text(json.dumps({**json.loads(ruta.read_text(encoding="utf-8")), "modulo": "MOD_H"}), encoding="utf-8")
    p = json.loads((salida / "plan/HIJO.json").read_text(encoding="utf-8"))
    (salida / "plan/HIJO2.json").write_text(json.dumps({**p, "formulario": "HIJO2"}), encoding="utf-8")
    shutil.copyfile(salida / "modelo/formulario/HIJO.json", salida / "modelo/formulario/HIJO2.json")
    destino = _app(tmp_path)
    _generar(salida, destino, "MOD_H")
    tareas = destino / "MOD_H/generado/TAREAS_IA.json"
    todo = tareas.read_text(encoding="utf-8")
    assert "HIJO2#" in todo
    _generar(salida, destino, "HIJO")
    assert tareas.read_text(encoding="utf-8") == todo


def test_etiquetas_de_botones_del_forms():
    """Los botones generados llevan el texto del botón del Forms que hace esa acción (no el nombre del built-in)."""
    from legacy_extractor.generacion.emisores.apex import _etiquetas_botones
    from legacy_extractor.model import Bloque, Codigo, Formulario, Item, Origen, Trigger

    o = Origen(fuente="xml_oficial", archivo="x.xml")

    def boton(nombre, etiqueta, codigo):
        t = Trigger(nombre="WHEN-BUTTON-PRESSED", nivel="item", ambito=nombre, origen=o, confianza="alta",
                    codigo=Codigo(texto=codigo, lineas=1))
        return Item(nombre=nombre, tipo="boton", etiqueta=etiqueta, origen=o, confianza="alta", triggers=[t])

    f = Formulario(id="formulario:F", nombre="F", origen=o, confianza="alta", bloques=[
        Bloque(nombre="A", origen=o, confianza="alta", items=[
            boton("ADD_BTN", "ADD NEW", "CREATE_RECORD;"), boton("DEL", "DELETE", "DELETE_RECORD; COMMIT_FORM;"),
            boton("SAVE", "SAVE", "commit_form;")]),
        Bloque(nombre="B", origen=o, confianza="alta", items=[]),
        Bloque(nombre="C", origen=o, confianza="alta", items=[boton("N1", "Nuevo", "CREATE_RECORD;"),
            boton("PAY", "PAY", "BEGIN IF :SYSTEM.FORM_STATUS = 'CHANGED' THEN COMMIT_FORM; END IF; pagar; END;"),
            boton("S2", "SAVE", "COMMIT_FORM; IF FORM_SUCCESS THEN MESSAGE('ok'); END IF;")])])
    e = _etiquetas_botones(f)
    assert e["A"] == {"nuevo": "ADD NEW", "borrar": "DELETE", "guardar": "SAVE"}
    # B sin botones: el texto si es el mismo en todo el formulario (borrar, guardar = dos "SAVE"); CREATE_RECORD tiene
    # dos textos distintos → nombre del built-in
    assert e["B"] == {"nuevo": "CREATE_RECORD", "borrar": "DELETE", "guardar": "SAVE"}
    assert e["C"]["nuevo"] == "Nuevo" and e["C"]["guardar"] == "SAVE"  # PAY guarda como paso previo: no cuenta


def test_generar_apex_copia_paquete(tmp_path):
    from test_planificar import FIXTURE_PAQ, _cfg_paquetes

    salida, destino = preparar(tmp_path, _cfg_paquetes(tmp_path), FIXTURE_PAQ), _app(tmp_path)
    mod = json.loads((salida / "plan/SINT_PKG.json").read_text())["modulo"]
    _generar(salida, destino, "SINT_PKG")
    for ext in ("pks", "pkb"):
        assert (destino / f"{mod}/sql/LX_SINT_PKG.{ext}").read_text() == (salida / f"plan/paquetes/LX_SINT_PKG.{ext}").read_text()
    t = {x["id"]: x for x in json.loads((destino / f"{mod}/generado/TAREAS_IA.json").read_text())["tareas"]}
    assert t["TRIGGER:B01.CODIGO.WHEN-VALIDATE-ITEM"]["paquete"]["procedimiento"] == "B01_CODIGO_WHEN_VALIDATE_ITEM"
    assert any(p.name.endswith("_manual_pkg.sql") for p in (destino / f"{mod}/sql").iterdir())
