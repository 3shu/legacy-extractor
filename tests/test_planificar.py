"""Fase planificar (paso 12c) sobre el fixture sintético SINT_GEN: pantallas, filtros de relación, lookups, LOV,
estados por elemento (completos frente a cobertura), configuración del cliente y determinismo."""

import json
import shutil
from pathlib import Path

from legacy_extractor.cli import main
from legacy_extractor.cobertura import elementos
from legacy_extractor.model import ADAPTADOR_DOCUMENTO

RAIZ = Path(__file__).resolve().parents[1]
FIXTURE = RAIZ / "tests" / "fixtures" / "generacion"
FIXTURE_LOV = RAIZ / "tests" / "fixtures" / "generacion_lov"


def preparar(tmp_path: Path, cliente: Path | None = None, fixture: Path = FIXTURE) -> Path:
    entrada, salida = tmp_path / "entrada", tmp_path / "salida"
    if not entrada.exists():
        shutil.copytree(fixture, entrada)
        assert main(["analizar", "--entrada", str(entrada), "--salida", str(salida)]) == 0
        assert main(["clasificar", str(salida)]) == 0
    args = ["planificar", str(salida)] + (["--cliente", str(cliente)] if cliente else [])
    assert main(args) == 0
    return salida


def test_plan_maestro_detalle(tmp_path):
    salida = preparar(tmp_path)
    plan = json.loads((salida / "plan/SINT_GEN.json").read_text(encoding="utf-8"))
    assert plan["formato_plan"] == "1" and plan["arquetipo"] == "maestro_detalle" and plan["titulo"] == "Clientes y pólizas"
    b01, b02 = plan["pantallas"]
    assert (b01["tabla"], b02["tabla"]) == ("CLIENTES", "POLIZAS")
    # la relación se vuelve filtro del detalle con la fila elegida del maestro
    assert b02["where"] == "(CODCLI = :b01_codcli)"
    assert b02["filtros"] == [{"param": "b01_codcli", "item": "B01.CODCLI", "fuente": "bloque"}]
    campos = {c["clave"]: c for c in b02["campos"]}
    assert campos["numpol"]["obligatorio"] and campos["numpol"]["longitud"] == 12 and campos["numpol"]["lov"] == "LV_RAMOS"
    assert campos["estado"]["lista"] == [{"etiqueta": "Activa", "valor": "A"}, {"etiqueta": "Anulada", "valor": "N"}]
    assert campos["descramo"]["columna"] is None and not campos["codcli"]["visible"]
    assert campos["numpol"]["tipo_verificado"] == "sin_bd" and campos["numpol"]["bd"] is None
    (lk,) = b02["lookups"]
    assert lk["patron"] == "lookup_descripcion@1" and lk["entradas"] == {"b02_numpol": {"campo": "numpol"}}
    assert lk["salidas"] == {"b02_descramo": "descramo"} and ":B02." not in lk["codigo"]
    (lv,) = b02["lovs"]
    assert lv["consulta"] == "SELECT codramo, descrip FROM ramos ORDER BY 1" and lv["columnas"] == ["CODRAMO", "DESCRIP"]
    # cada id de cobertura tiene un estado; lo no reconocido va a la IA
    modelo = ADAPTADOR_DOCUMENTO.validate_json((salida / "modelo/formulario/SINT_GEN.json").read_text()).artefacto
    assert set(plan["elementos"]) == set(elementos(modelo))
    assert plan["pendientes_ia"] == ["TRIGGER:B02.WHEN-VALIDATE-RECORD", "ITEM:B02.ANULAR",
                                   "TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED"] and plan["pendientes_humano"] == []
    assert plan["elementos"]["TRIGGER:B02.POST-QUERY"]["via"] == "generado"


def test_cliente_y_determinismo(tmp_path, capsys):
    salida = preparar(tmp_path)
    copia = tmp_path / "copia"
    shutil.copytree(salida, copia)
    preparar(tmp_path)
    capsys.readouterr()
    assert main(["comparar", str(copia), str(salida)]) == 0
    assert "Sin diferencias" in capsys.readouterr().out
    # un bloque marcado por el cliente como sin equivalente pasa a decisión humana
    cfg = tmp_path / "config"
    cfg.mkdir()
    (cfg / "generacion.yaml").write_text("bloques_humano:\n  B02: prueba\n", encoding="utf-8")
    plan = json.loads((preparar(tmp_path, cfg) / "plan/SINT_GEN.json").read_text(encoding="utf-8"))
    assert "BLOQUE:B02" in plan["pendientes_humano"] and "TRIGGER:B02.WHEN-VALIDATE-RECORD" in plan["pendientes_humano"]


def test_sin_clasificacion(tmp_path, capsys):
    assert main(["planificar", str(tmp_path)]) == 2
    assert "clasificar" in capsys.readouterr().err


def test_bloque_estandar_heredado(tmp_path):
    """bloques_estandar: el trigger heredado del estándar (FR_TB de la barra) se da por generado; el propio no."""
    entrada = tmp_path / "entrada"
    shutil.copytree(RAIZ / "tests/fixtures/herencia", entrada)
    salida, cfg = tmp_path / "salida", tmp_path / "config"
    cfg.mkdir()
    (cfg / "generacion.yaml").write_text("bloques_estandar:\n  TB_CTRL: barra estándar\n", encoding="utf-8")
    assert main(["analizar", "--entrada", str(entrada), "--salida", str(salida)]) == 0
    assert main(["clasificar", str(salida)]) == 0
    assert main(["planificar", str(salida), "--cliente", str(cfg)]) == 0
    hijo = json.loads((salida / "plan/HIJO.json").read_text(encoding="utf-8"))["elementos"]
    padre = json.loads((salida / "plan/PADRE.json").read_text(encoding="utf-8"))["elementos"]
    assert hijo["TRIGGER:TB_CTRL.WHEN-BUTTON-PRESSED"] == {"via": "generado", "destino": "barra estándar (heredado)"}
    assert padre["TRIGGER:TB_CTRL.WHEN-BUTTON-PRESSED"]["via"] == "pendiente_ia"


def test_lov_con_binds_y_de_parametros(tmp_path):
    """LOV con binds: se reescriben como los filtros (pantalla, fila elegida o registro del modal); los criterios
    de pantalla llevan su LOV."""
    plan = json.loads((preparar(tmp_path, fixture=FIXTURE_LOV) / "plan/SINT_LOV.json").read_text(encoding="utf-8"))
    params = {p["param"]: p for p in plan["parametros_pantalla"]}
    assert (params["b01_codpol"]["lov"], params["b01_numpol"]["lov"]) == ("LV_PROD", "LV_POL")
    lovs = {x["lov"]: x for x in plan["lovs_parametros"]}
    assert lovs["LV_PROD"]["binds"] == [] and lovs["LV_PROD"]["retorno"] == {"CODPROD": "B01.CODPOL"}
    assert lovs["LV_POL"]["consulta"] == "SELECT numpol FROM poliza WHERE codprod = :b01_codpol ORDER BY 1 DESC"
    assert lovs["LV_POL"]["binds"] == [{"param": "b01_codpol", "item": "B01.CODPOL", "fuente": "pantalla"}]
    (b02,) = plan["pantallas"]
    (plan_lov,) = b02["lovs"]
    assert plan_lov["consulta"] == "SELECT codplan, descplan FROM plan_prod WHERE codprod = :b02_codpol"
    assert plan_lov["binds"] == [{"param": "b02_codpol", "item": "B02.CODPOL", "fuente": "registro"}]
    assert b02["filtros"] == [{"param": "b01_codpol", "item": "B01.CODPOL", "fuente": "pantalla"},
                              {"param": "b01_numpol", "item": "B01.NUMPOL", "fuente": "pantalla"}]
    assert plan["pendientes_ia"] == [] and plan["elementos"]["LOV:LV_POL"]["via"] == "generado"



# --------------------------------------------------------------------------- paso 12e: extracción a paquetes

FIXTURE_PAQ = RAIZ / "tests" / "fixtures" / "paquetes"


def _cfg_paquetes(tmp_path: Path) -> Path:
    cliente = tmp_path / "cfg"
    cliente.mkdir(exist_ok=True)
    (cliente / "generacion.yaml").write_text("extraer_paquetes: true\n", encoding="utf-8")
    return cliente


def test_paquetes_desactivados_por_defecto(tmp_path):
    salida = preparar(tmp_path, fixture=FIXTURE_PAQ)
    assert not (salida / "plan/paquetes").exists()
    plan = json.loads((salida / "plan/SINT_PKG.json").read_text())
    assert "paquete" not in plan["elementos"]["TRIGGER:B01.PRE-INSERT"] and plan["paquete"] is None


def test_paquetes_activados(tmp_path):
    salida = preparar(tmp_path, _cfg_paquetes(tmp_path), FIXTURE_PAQ)
    plan = json.loads((salida / "plan/SINT_PKG.json").read_text())
    e = plan["elementos"]["TRIGGER:B01.PRE-INSERT"]
    assert e["via"] == "pendiente_ia" and e["razon"] == "extraído a LX_SINT_PKG.B01_PRE_INSERT: conectar la llamada"
    assert e["paquete"]["procedimiento"] == "B01_PRE_INSERT"
    assert plan["elementos"]["TRIGGER:B01.KEY-COMMIT"]["paquete_descartado"] == "categoria:transaccion"
    assert "privada" in plan["elementos"]["UNIDAD:CALCULAR_DESCUENTO"]["razon"]
    assert (salida / "plan/paquetes/LX_SINT_PKG.pkb").is_file() and (salida / "plan/paquetes/LX_SINT_PKG.pks").is_file()
    assert plan["paquete"] == "LX_SINT_PKG"


def test_generacion_yaml_clave_desconocida(tmp_path):
    cliente = tmp_path / "cfg"
    cliente.mkdir()
    (cliente / "generacion.yaml").write_text("extraer_paquete: true\n", encoding="utf-8")
    from legacy_extractor.generacion.plan import _config
    import pytest
    with pytest.raises(ValueError):
        _config(cliente)


def test_paquete_existente_igual_no_bloquea(tmp_path, capsys):
    cliente = _cfg_paquetes(tmp_path)
    salida = preparar(tmp_path, cliente, FIXTURE_PAQ)
    pks = (salida / "plan/paquetes/LX_SINT_PKG.pks").read_text()

    def con_paquete(texto: str) -> None:
        ruta = tmp_path / "entrada/bd/LX_SINT_PKG.lxbd.json"
        s = json.loads(ruta.read_text())
        s["objetos"] = [o for o in s["objetos"] if o["object_name"] != "LX_SINT_PKG"] + \
            [{"object_name": "LX_SINT_PKG", "object_type": "PACKAGE", "status": "VALID"}]
        s["fuente"] = [x for x in s["fuente"] if x["name"] != "LX_SINT_PKG"] + \
            [{"name": "LX_SINT_PKG", "texto": texto, "type": "PACKAGE"}]
        ruta.write_text(json.dumps(s))
        assert main(["analizar", "--entrada", str(tmp_path / "entrada"), "--salida", str(salida)]) == 0
        capsys.readouterr()
        assert main(["planificar", str(salida), "--cliente", str(cliente)]) == 0

    # instalado y reextraído con db-extraer: el diccionario guarda el texto sin CREATE OR REPLACE ni la barra
    con_paquete(pks.replace("CREATE OR REPLACE ", "").rstrip("/\n "))
    assert (salida / "plan/paquetes/LX_SINT_PKG.pks").read_text() == pks
    assert "ya existe" not in capsys.readouterr().out

    con_paquete("PACKAGE lx_sint_pkg AS\n  PROCEDURE otra;\nEND lx_sint_pkg;")
    assert not (salida / "plan/paquetes/LX_SINT_PKG.pks").exists()
    assert "LX_SINT_PKG ya existe en la BD con otro contenido: no se genera" in capsys.readouterr().out
    plan = json.loads((salida / "plan/SINT_PKG.json").read_text())
    assert plan["paquete"] is None and "paquete" not in plan["elementos"]["TRIGGER:B01.PRE-INSERT"]
