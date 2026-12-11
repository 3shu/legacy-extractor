"""Fase verificar (paso 12d): comprobación estructural de un módulo generado + resuelto a mano."""

import json
from pathlib import Path

import pytest

from legacy_extractor.cli import main
from legacy_extractor.verificar import _ids_origen, filas
from test_generar import _app, _generar
from test_planificar import preparar

MOD = "MOD_SINT_GEN"
FILAS = (
    "| `TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED` | trigger | `web/.../manual` botones | no aplica | migrado |\n"
    "| `TRIGGER:B02.WHEN-VALIDATE-RECORD` | trigger | `api/.../manual` validar | no aplica | migrado |\n"
    "| `ITEM:B02.ANULAR` | item | botón del modal (`web/src/routes/_app/mod-sint-gen/sint-gen.tsx`) | no aplica | migrado |\n"
)
ORIGEN = "// Origen: TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED, TRIGGER:B02.WHEN-VALIDATE-RECORD\n"


def _resuelto(tmp_path: Path, filas: str = FILAS, origen: str = ORIGEN) -> tuple[Path, Path]:
    """SINT_GEN con sus tres pendientes resueltos a mano y su Origen en manual/."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    (destino / MOD).mkdir(parents=True)
    (destino / MOD / "TRAZABILIDAD_SINT_GEN.md").write_text(filas, encoding="utf-8")
    _generar(salida, destino)
    (destino / "aplicacion/api/src/mod-sint-gen/manual/sint-gen/reglas.ts").write_text(origen, encoding="utf-8")
    return salida, destino


def _v(salida: Path, destino: Path, modulo: str = MOD) -> int:
    return main(["verificar", str(salida), modulo, "--destino", "react", "--destino-dir", str(destino)])


def _md(destino: Path) -> str:
    return (destino / MOD / "VERIFICACION.md").read_text(encoding="utf-8")


def test_verificar_sin_diferencias(tmp_path):
    salida, destino = _resuelto(tmp_path)
    assert _v(salida, destino) == 0
    ruta = destino / MOD / "VERIFICACION.json"
    j = json.loads(ruta.read_text(encoding="utf-8"))
    assert j["total_diferencias"] == 0 and j["formularios"]["SINT_GEN"]["sombra"] == "sin sombra"
    assert "omitido" in _md(destino)
    antes = ruta.read_bytes()
    assert _v(salida, destino) == 0 and ruta.read_bytes() == antes


def _sin_resolver(tmp_path):
    salida, destino = preparar(tmp_path), _app(tmp_path)
    _generar(salida, destino)
    return salida, destino, ["pendiente-ia", "TRIGGER:B02.WHEN-VALIDATE-RECORD", "TAREAS_IA"]


def _humano(tmp_path):
    filas = FILAS.replace("botón del modal (`web/src/routes/_app/mod-sint-gen/sint-gen.tsx`) | no aplica | migrado",
                          "decisión del cliente | no aplica | pendiente-humano: prueba")
    return *_resuelto(tmp_path, filas), ["pendiente-humano", "ITEM:B02.ANULAR"]


def _sin_origen(tmp_path):
    return *_resuelto(tmp_path, origen="// sin nada\n"), ["Origen", "TRIGGER:B02.WHEN-VALIDATE-RECORD"]


def _archivo_borrado(tmp_path):
    salida, destino = _resuelto(tmp_path)
    (destino / "aplicacion/api/src/mod-sint-gen/generado/sint-gen/dto.ts").unlink()
    return salida, destino, ["api/src/mod-sint-gen/generado/sint-gen/dto.ts"]


def _ruta_citada(tmp_path):
    filas = FILAS.replace("web/src/routes/_app/mod-sint-gen/sint-gen.tsx", "web/src/no/existe.tsx")
    return *_resuelto(tmp_path, filas), ["web/src/no/existe.tsx"]


def _sin_razon(tmp_path):
    filas = FILAS.replace("botón del modal (`web/src/routes/_app/mod-sint-gen/sint-gen.tsx`) | no aplica | migrado",
                          " | no aplica | no migrado")
    return *_resuelto(tmp_path, filas), ["sin razón", "ITEM:B02.ANULAR"]


def _sombra(tmp_path):
    salida, destino = _resuelto(tmp_path)
    (destino / MOD / "sombra").mkdir()
    (destino / MOD / "sombra/RESULTADOS_SOMBRA_SINT_GEN.md").write_text(
        "# Sombra\n\nComparaciones: 3 · diferencias: 1 · no cubre: 0\n", encoding="utf-8")
    return salida, destino, ["sombra", "1 diferencias"]


@pytest.mark.parametrize("caso", [_sin_resolver, _humano, _sin_origen, _archivo_borrado, _ruta_citada, _sin_razon, _sombra])
def test_cada_regla_da_diferencia(tmp_path, caso):
    salida, destino, textos = caso(tmp_path)
    assert _v(salida, destino) == 1
    md = _md(destino)
    for t in textos:
        assert t in md, (t, md)


def test_filas_normaliza_ids():
    assert filas("| ` trigger:b02.x ` | t | `a/b` | - | no migrado: sin uso |") == {"TRIGGER:B02.X": ("`a/b`", "no migrado: sin uso")}


def test_pendiente_cuenta_una_vez(tmp_path):
    """Un pendiente sale como fila pendiente-ia y como tarea: es una sola diferencia."""
    salida, destino, _ = _sin_resolver(tmp_path)
    assert _v(salida, destino) == 1
    j = json.loads((destino / MOD / "VERIFICACION.json").read_text(encoding="utf-8"))
    assert j["total_diferencias"] == 3


def test_ids_origen_sin_puntuacion_final(tmp_path):
    a = tmp_path / "reglas.ts"
    a.write_text("/** Origen: TRIGGER:B3_2.T.WHEN-VALIDATE-ITEM: :X := 1. */\n// Origen: TRIGGER:B0.KEY-EXEQRY. Otro; UNIDAD:U\n", encoding="utf-8")
    assert _ids_origen([a]) == {"TRIGGER:B3_2.T.WHEN-VALIDATE-ITEM", "TRIGGER:B0.KEY-EXEQRY", "UNIDAD:U"}
    a.write_text("-- Origen: trigger:b02.when-validate-record (como en la trazabilidad)\n", encoding="utf-8")
    assert _ids_origen([a]) == {"TRIGGER:B02.WHEN-VALIDATE-RECORD"}


def test_errores(tmp_path):
    salida, destino = _resuelto(tmp_path)
    assert _v(salida, destino, "NO_EXISTE") == 2
    (salida / "modelo/formulario/SINT_GEN.json").unlink()
    assert _v(salida, destino) == 2
