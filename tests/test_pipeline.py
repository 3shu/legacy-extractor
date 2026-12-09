import json
from pathlib import Path

from conftest import ExtractorFalso

from legacy_extractor.cli import main
from legacy_extractor.pipeline import analizar, clasificar, descubrir


def _modelo(salida: Path) -> dict[str, str]:
    return {p.relative_to(salida).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted((salida / "modelo").rglob("*.json"))}


def test_clasificacion(tmp_path):
    (tmp_path / "a.xml").write_text("<?xml version='1.0'?><Module version='x'>", encoding="utf-8")
    (tmp_path / "r.xml").write_text("<?xml version='1.0'?><report name='R'>", encoding="utf-8")
    (tmp_path / "z.xml").write_text("<otra/>", encoding="utf-8")
    assert clasificar(tmp_path / "a.xml") == "xml_forms"
    assert clasificar(tmp_path / "r.xml") == "xml_reporte"
    assert clasificar(tmp_path / "z.xml") == "xml_desconocido"
    assert clasificar(Path("X.FMB")) == "fmb"
    assert clasificar(Path("lib.PLD")) == "pld"
    assert clasificar(Path("x.txt")) is None


def test_descubrimiento_estable_ignora_ocultos(entrada):
    rels = [p.relative_to(entrada).as_posix() for p, _ in descubrir(entrada)]
    assert rels == ["MENU.MMB", "ORDERS_fmb.xml", "sub carpeta/clientes con espacio_fmb.xml"]


def test_idempotente_y_cache(entrada, tmp_path):
    ext = ExtractorFalso()
    s = tmp_path / "salida"
    e1 = analizar(entrada, s, [ext])
    m1 = _modelo(s)
    assert ext.llamadas == 2
    assert {r.estado for r in e1.archivos} == {"ok", "sin_extractor"}
    e2 = analizar(entrada, s, [ext])
    assert ext.llamadas == 2, "la segunda ejecución debe salir de caché"
    assert _modelo(s) == m1
    assert sum(r.estado == "cache" for r in e2.archivos) == 2
    # cambiar un archivo invalida solo su entrada de caché
    (entrada / "ORDERS_fmb.xml").write_text("BEGIN COMMIT_FORM; END;", encoding="utf-8")
    analizar(entrada, s, [ext])
    assert ext.llamadas == 3


def test_error_no_detiene_proceso(entrada, tmp_path):
    (entrada / "ROTO_fmb.xml").write_text("FALLA", encoding="utf-8")
    ejec = analizar(entrada, tmp_path / "s", [ExtractorFalso()])
    estados = {r.archivo: r.estado for r in ejec.archivos}
    assert estados["ROTO_fmb.xml"] == "error"
    assert estados["ORDERS_fmb.xml"] == "ok"
    rep = json.loads((tmp_path / "s" / "reporte_ejecucion.json").read_text(encoding="utf-8"))
    assert rep["totales"]["error"] == 1
    assert "archivo corrupto simulado" in [r for r in rep["archivos"] if r["archivo"] == "ROTO_fmb.xml"][0]["mensaje"]


def test_cache_corrupta_se_reprocesa(entrada, tmp_path):
    ext = ExtractorFalso()
    s = tmp_path / "s"
    analizar(entrada, s, [ext])
    for f in (s / ".cache").rglob("*.json"):
        f.write_text("{basura", encoding="utf-8")
    analizar(entrada, s, [ext])
    assert ext.llamadas == 4


def test_duplicado_gana_mayor_confianza(tmp_path):
    d = tmp_path / "e"
    (d / "a").mkdir(parents=True)
    (d / "b").mkdir()
    (d / "a" / "X_fmb.xml").write_text("BEGIN NULL; END;", encoding="utf-8")
    (d / "b" / "X_fmb.xml").write_text("BEGIN NULL; END; -- otro", encoding="utf-8")

    class Mixto(ExtractorFalso):
        def extraer(self, ruta, rel, sha):
            r = super().extraer(ruta, rel, sha)
            r[0].confianza = "media" if rel.startswith("a/") else "alta"
            return r

    ejec = analizar(d, tmp_path / "s", [Mixto()])
    doc = json.loads((tmp_path / "s/modelo/formulario/X.json").read_text(encoding="utf-8"))
    assert doc["artefacto"]["origen"]["archivo"] == "b/X_fmb.xml"
    assert ejec.avisos


def test_cli_validar_y_comparar(entrada, tmp_path, capsys):
    a, b = tmp_path / "a", tmp_path / "b"
    analizar(entrada, a, [ExtractorFalso()])
    analizar(entrada, b, [ExtractorFalso()])
    assert main(["validar-modelo", str(a)]) == 0
    assert main(["comparar", str(a), str(b)]) == 0
    f = b / "modelo/formulario/ORDERS.json"
    f.write_text(f.read_text(encoding="utf-8").replace("BEGIN NULL", "BEGIN COMMIT"), encoding="utf-8")
    assert main(["comparar", str(a), str(b)]) == 1
    assert "texto" in capsys.readouterr().out
    (b / "docs" / "INVENTARIO.md").write_text("otro\n", encoding="utf-8")
    (b / "docs" / "EXTRA.md").write_text("x\n", encoding="utf-8")
    assert main(["comparar", str(a), str(b)]) == 1
    out = capsys.readouterr().out
    assert "~ docs/INVENTARIO.md" in out and "+ solo en B: docs/EXTRA.md" in out and "reporte_ejecucion" not in out
    f.write_text('{"schema_version": "1.0.0", "artefacto": {"tipo": "formulario"}}', encoding="utf-8")
    assert main(["validar-modelo", str(b)]) == 1


def test_cli_analizar_entrada_inexistente(tmp_path):
    assert main(["analizar", "--entrada", str(tmp_path / "no"), "--salida", str(tmp_path / "s")]) == 2
