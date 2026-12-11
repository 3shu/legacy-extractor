"""Fase generar --destino react (paso 12c): archivos generados, manual/ intocable, enganches, trazabilidad con
cobertura 0/0, tareas para la IA e idempotencia. No compila TypeScript (eso se hace en la app del cliente)."""

import json
import shutil
from pathlib import Path

from legacy_extractor.cli import main
from test_planificar import FIXTURE_LOV, preparar

RAIZ = Path(__file__).resolve().parents[1]
PLANTILLA = RAIZ / "react" / "plantillas" / "aplicacion"


def _app(tmp_path: Path) -> Path:
    destino = tmp_path / "react"
    shutil.copytree(PLANTILLA, destino / "aplicacion", ignore=shutil.ignore_patterns("node_modules", "dist", ".tanstack"))
    return destino


def _generar(salida: Path, destino: Path, objetivo="MOD_SINT_GEN") -> None:
    assert main(["generar", str(salida), objetivo, "--destino", "react", "--destino-dir", str(destino)]) == 0


def _arbol(d: Path) -> dict:
    return {str(p.relative_to(d)): p.read_bytes() for p in sorted(d.rglob("*")) if p.is_file()}


def test_generar_react(tmp_path, capsys):
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _generar(salida, destino)
    app = destino / "aplicacion"
    svc = (app / "api/src/mod-sint-gen/generado/sint-gen/sint-gen.service.ts").read_text(encoding="utf-8")
    assert "FROM POLIZAS WHERE (CODCLI = :b01_codcli)" in svc and "WHERE ROWID = CHARTOROWID(:rowid_)" in svc
    assert "// Generado: lookup_descripcion@1 · Origen: TRIGGER:B02.POST-QUERY" in svc
    assert "SELECT codramo, descrip FROM ramos ORDER BY 1" in svc
    dto = (app / "api/src/mod-sint-gen/generado/sint-gen/dto.ts").read_text(encoding="utf-8")
    assert "@IsNotEmpty() @MaxLength(12) numpol!: string;" in dto and "descramo" not in dto
    assert "GeneradoModule" in (app / "api/src/main.ts").read_text(encoding="utf-8")
    assert "SintGenController" in (app / "api/src/generado.module.ts").read_text(encoding="utf-8")
    assert "menuGenerado" in (app / "web/src/components/layout/data/sidebar-data.ts").read_text(encoding="utf-8")
    assert (app / "web/src/routes/_app/mod-sint-gen/sint-gen.tsx").is_file()
    assert (app / "web/src/generado/pantalla-generada.tsx").is_file()
    defi = (app / "web/src/features/mod-sint-gen/generado/sint-gen/definicion.ts").read_text(encoding="utf-8")
    assert '"copiaDe": {\n' in defi and '"ruta": "/api/mod-sint-gen/sint-gen/lov/lv-ramos"' in defi
    # ganchos de manual/: botones (etiqueta tal cual del .fmb), acciones de la API, validación por ítem
    assert '"botones": [\n        {\n          "item": "B02.ANULAR",\n          "etiqueta": "Anular"' in defi
    assert "acciones?: Record<string, Accion>" in svc and "accion(nombre: string, cuerpo: Fila)" in svc
    ctl = (app / "api/src/mod-sint-gen/generado/sint-gen/sint-gen.controller.ts").read_text(encoding="utf-8")
    assert "@Post('accion/:nombre')" in ctl
    tipos = (app / "web/src/generado/tipos.ts").read_text(encoding="utf-8")
    assert all(g in tipos for g in ("botones?:", "validarItem?:", "etiquetas?:", "mensajeGuardado?:", "parametros?:", "sinFilas?:"))
    docs = destino / "MOD_SINT_GEN/generado"
    t, _, boton = json.loads((docs / "TAREAS_IA.json").read_text(encoding="utf-8"))["tareas"]
    assert boton["id"] == "TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED"
    assert t["id"] == "TRIGGER:B02.WHEN-VALIDATE-RECORD" and t["rutinas"] == ["PKG_POLIZAS.VALIDA"]
    assert t["items"] == ["B02.CODCLI", "B02.ESTADO", "B02.NUMPOL"] and t["destino"]["api"].endswith("manual/sint-gen/reglas.ts")
    (f,) = json.loads((docs / "manifiesto_generado.json").read_text(encoding="utf-8"))["formularios"]
    assert f["elementos"] == {"total": 15, "generado": 12, "pendiente_ia": 3, "pendiente_humano": 0,
                                "resuelto_manual": 0}
    capsys.readouterr()
    assert main(["cobertura", str(salida / "modelo/formulario/SINT_GEN.json"), str(docs / "TRAZABILIDAD_SINT_GEN.md")]) == 0
    assert "Faltan (0)" in capsys.readouterr().out


def test_idempotente_y_manual_intocable(tmp_path):
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _generar(salida, destino)
    reglas = destino / "aplicacion/api/src/mod-sint-gen/manual/sint-gen/reglas.ts"
    reglas.write_text(reglas.read_text(encoding="utf-8") + "// Origen: TRIGGER:B02.WHEN-VALIDATE-RECORD (a mano)\n", encoding="utf-8")
    antes = _arbol(destino)
    _generar(salida, destino)
    _generar(salida, destino, "SINT_GEN")  # por formulario: mismo resultado
    assert _arbol(destino) == antes
    # lo generado que sobra se borra; manual/ se queda
    basura = destino / "aplicacion/api/src/mod-sint-gen/generado/sint-gen/viejo.ts"
    basura.write_text("x", encoding="utf-8")
    _generar(salida, destino)
    assert not basura.exists() and "(a mano)" in reglas.read_text(encoding="utf-8")


def test_resueltas_a_mano(tmp_path, capsys):
    """Lo resuelto en <MÓDULO>/TRAZABILIDAD_<FORM>.md (manual) reemplaza su fila generada y sale de TAREAS_IA.json."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    fila = "| `TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED` | trigger | `web/.../manual/sint-gen/reglas.ts` | pendiente | migrado |"
    humano = "| `ITEM:B02.ANULAR` | item | decisión del cliente | no aplica | pendiente-humano: prueba |"
    (destino / "MOD_SINT_GEN").mkdir(parents=True)
    (destino / "MOD_SINT_GEN/TRAZABILIDAD_SINT_GEN.md").write_text(f"# a mano\n\n{fila}\n{humano}\n", encoding="utf-8")
    _generar(salida, destino)
    docs = destino / "MOD_SINT_GEN/generado"
    traz = (docs / "TRAZABILIDAD_SINT_GEN.md").read_text(encoding="utf-8")
    assert fila in traz and traz.count("TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED") == 1
    ids = [t["id"] for t in json.loads((docs / "TAREAS_IA.json").read_text(encoding="utf-8"))["tareas"]]
    assert ids == ["TRIGGER:B02.WHEN-VALIDATE-RECORD"]
    (f,) = json.loads((docs / "manifiesto_generado.json").read_text(encoding="utf-8"))["formularios"]
    assert (f["elementos"]["resuelto_manual"], f["elementos"]["pendiente_humano"]) == (1, 1)
    capsys.readouterr()
    assert main(["cobertura", str(salida / "modelo/formulario/SINT_GEN.json"), str(docs / "TRAZABILIDAD_SINT_GEN.md")]) == 0


def test_lov_con_binds(tmp_path, capsys):
    salida, destino = preparar(tmp_path, fixture=FIXTURE_LOV), _app(tmp_path)
    _generar(salida, destino, "SINT_LOV")
    app = destino / "aplicacion"
    mod = next((app / "api/src").glob("*/generado/sint-lov")).parent.parent.name
    svc = (app / f"api/src/{mod}/generado/sint-lov/sint-lov.service.ts").read_text(encoding="utf-8")
    assert "lovLV_POL(q: Filtros)" in svc and "{ b01_codpol: valor(q.b01_codpol) }" in svc
    assert "lovLV_PROD(q: Filtros)" in svc and "WHERE codprod = :b02_codpol" in svc
    ctl = (app / f"api/src/{mod}/generado/sint-lov/sint-lov.controller.ts").read_text(encoding="utf-8")
    assert "lovLV_POL(@Query() q: Record<string, string | undefined>)" in ctl
    defi = json.loads((app / f"web/src/features/{mod}/generado/sint-lov/definicion.ts").read_text(encoding="utf-8")
                      .split("export const definicion: Definicion = ", 1)[1])
    params = {x["param"]: x for x in defi["parametros"]}
    assert params["b01_codpol"]["lov"] == {"ruta": f"/api/{mod}/sint-lov/lov/lv-prod", "retorno": {"CODPROD": "b01_codpol"},
                                           "binds": []}
    assert params["b01_numpol"]["lov"]["binds"] == [{"param": "b01_codpol", "fuente": "pantalla", "bloque": "B01", "clave": "codpol"}]
    lov_plan = defi["bloques"][0]["lovs"]["LV_PLAN"]
    assert lov_plan["binds"] == [{"param": "b02_codpol", "fuente": "registro", "bloque": "B02", "clave": "codpol"}]


def test_errores(tmp_path, capsys):
    salida = preparar(tmp_path)
    assert main(["generar", str(salida), "MOD_SINT_GEN", "--destino-dir", str(tmp_path / "nada")]) == 2
    assert "react/plantillas/aplicacion" in capsys.readouterr().err
    assert main(["generar", str(salida), "NO_EXISTE", "--destino-dir", str(_app(tmp_path))]) == 2


def test_react_bytes_sin_cambio(tmp_path):
    """Golden de la salida React (lo que difiere de la plantilla): protege el paso de lo común a comun.py."""
    import os

    golden = RAIZ / "tests" / "golden" / "generar_react"
    base = _arbol(PLANTILLA)
    generados = {}
    for fixture, objetivo in ((None, "MOD_SINT_GEN"), (FIXTURE_LOV, "SINT_LOV")):
        t = tmp_path / objetivo
        salida = preparar(t) if fixture is None else preparar(t, fixture=fixture)
        destino = _app(t)
        _generar(salida, destino, objetivo)
        arbol = _arbol(destino)
        generados.update({f"{objetivo}/{k}": v for k, v in arbol.items()
                          if not (k.startswith("aplicacion/") and base.get(k[len("aplicacion/"):]) == v)})
    if os.environ.get("LX_ACTUALIZAR_GOLDEN") == "1":
        shutil.rmtree(golden, ignore_errors=True)
        for rel, b in generados.items():
            (golden / rel).parent.mkdir(parents=True, exist_ok=True)
            (golden / rel).write_bytes(b)
    assert generados == _arbol(golden), "Regenerar con LX_ACTUALIZAR_GOLDEN=1 y revisar el diff"


def test_generar_copia_paquete(tmp_path):
    from test_planificar import FIXTURE_PAQ, _cfg_paquetes

    salida, destino = preparar(tmp_path, _cfg_paquetes(tmp_path), FIXTURE_PAQ), _app(tmp_path)
    mod = json.loads((salida / "plan/SINT_PKG.json").read_text())["modulo"]
    _generar(salida, destino, "SINT_PKG")
    for ext in ("pks", "pkb"):
        assert (destino / f"{mod}/sql/LX_SINT_PKG.{ext}").read_text() == (salida / f"plan/paquetes/LX_SINT_PKG.{ext}").read_text()
    t = {x["id"]: x for x in json.loads((destino / f"{mod}/generado/TAREAS_IA.json").read_text())["tareas"]}
    assert t["TRIGGER:B01.PRE-INSERT"]["paquete"]["nombre"] == "LX_SINT_PKG"
    assert "paquete" not in t["TRIGGER:B01.KEY-COMMIT"]
    manifiesto = json.loads((destino / f"{mod}/generado/manifiesto_generado.json").read_text())
    assert manifiesto["paquetes_bd"] == [f"{mod}/sql/LX_SINT_PKG.pkb", f"{mod}/sql/LX_SINT_PKG.pks"]


def test_filas_a_mano_sin_distinguir_mayusculas(tmp_path, capsys):
    """Un id en minúsculas cuenta igual (como en `cobertura`); uno que no está en el plan da AVISO, no se ignora callado."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    fila = "| `trigger:b02.anular.when-button-pressed` | trigger | `web/.../manual/sint-gen/reglas.ts` | pendiente | migrado |"
    errata = "| `TRIGGER:B02.ANULR.WHEN-BUTTON-PRESSED` | trigger | x | pendiente | migrado |"
    (destino / "MOD_SINT_GEN").mkdir(parents=True)
    (destino / "MOD_SINT_GEN/TRAZABILIDAD_SINT_GEN.md").write_text(f"{fila}\n{errata}\n", encoding="utf-8")
    capsys.readouterr()
    _generar(salida, destino)
    docs = destino / "MOD_SINT_GEN/generado"
    ids = [t["id"] for t in json.loads((docs / "TAREAS_IA.json").read_text(encoding="utf-8"))["tareas"]]
    assert "TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED" not in ids
    assert "trigger:b02.anular" in (docs / "TRAZABILIDAD_SINT_GEN.md").read_text(encoding="utf-8")
    err = capsys.readouterr().err
    assert "TRIGGER:B02.ANULR.WHEN-BUTTON-PRESSED" in err and "ANULAR" not in err


def test_menu_por_modulo_y_submodulo(tmp_path):
    """Menú: un grupo por módulo; un submódulo (modulos.yaml) es una opción desplegable. Migra el enganche antiguo."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    man = salida / "migracion" / "manifiesto_MOD_SINT_GEN.json"
    d = json.loads(man.read_text(encoding="utf-8"))
    for a in d["artefactos"]:
        if a["id"].upper() == "FORMULARIO:SINT_GEN":
            a["submodulo"] = "CLIENTES"
    man.write_text(json.dumps(d), encoding="utf-8")
    datos = destino / "aplicacion/web/src/components/layout/data"
    s = (datos / "sidebar-data.ts").read_text(encoding="utf-8")
    (datos / "sidebar-data.ts").write_text(
        s.replace("import { type SidebarData } from '../types'", "import { type SidebarData } from '../types'\nimport { menuGenerado } from './generado'")
        .replace("navGroups: [],", "navGroups: [{ items: menuGenerado }],"), encoding="utf-8")
    _generar(salida, destino, "MOD_SINT_GEN")
    menu = (datos / "generado.ts").read_text(encoding="utf-8")
    assert 'title: "MOD_SINT_GEN",' in menu and 'title: "CLIENTES",' in menu
    assert menu.index('"CLIENTES"') < menu.index('"Clientes y pólizas"')
    assert "navGroups: menuGenerado," in (datos / "sidebar-data.ts").read_text(encoding="utf-8")
