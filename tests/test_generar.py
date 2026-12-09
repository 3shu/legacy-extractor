"""Fase generar --destino react (paso 12c): archivos generados, manual/ intocable, enganches, trazabilidad con
cobertura 0/0, tareas para la IA e idempotencia. No compila TypeScript (eso se hace en la app del cliente)."""

import json
import shutil
from pathlib import Path

from legacy_extractor.cli import main
from test_planificar import preparar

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
    docs = destino / "MOD_SINT_GEN/generado"
    (t,) = json.loads((docs / "TAREAS_IA.json").read_text(encoding="utf-8"))["tareas"]
    assert t["id"] == "TRIGGER:B02.WHEN-VALIDATE-RECORD" and t["rutinas"] == ["PKG_POLIZAS.VALIDA"]
    assert t["items"] == ["B02.CODCLI", "B02.ESTADO", "B02.NUMPOL"] and t["destino"]["api"].endswith("manual/sint-gen/reglas.ts")
    (f,) = json.loads((docs / "manifiesto_generado.json").read_text(encoding="utf-8"))["formularios"]
    assert f["elementos"] == {"total": 13, "generado": 12, "pendiente_ia": 1, "pendiente_humano": 0}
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


def test_errores(tmp_path, capsys):
    salida = preparar(tmp_path)
    assert main(["generar", str(salida), "MOD_SINT_GEN", "--destino-dir", str(tmp_path / "nada")]) == 2
    assert "react/plantillas/aplicacion" in capsys.readouterr().err
    assert main(["generar", str(salida), "NO_EXISTE", "--destino-dir", str(_app(tmp_path))]) == 2
