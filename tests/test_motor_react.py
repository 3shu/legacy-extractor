"""Motor de migración a React + NestJS (paso 12): archivos, skill y plantillas coherentes y sin restos de la demo."""

import re
from pathlib import Path

import pytest

from legacy_extractor.cobertura import ids_trazabilidad

RAIZ = Path(__file__).resolve().parents[1]
SKILL = RAIZ / ".claude" / "skills" / "migrar-react" / "SKILL.md"
GUIA = RAIZ / "react" / "GUIA_MIGRACION_REACT.md"
PLANTILLAS = RAIZ / "react" / "plantillas"
ARCHIVOS = [
    "react/README.md",
    "react/GUIA_MIGRACION_REACT.md",
    "react/ATRIBUCION.md",
    "react/LICENSE-MIT-0",
    "react/referencia/LEEME.md",
    "react/referencia/equivalencias.md",
    "react/referencia/convenciones.md",
    "react/referencia/seguridad.md",
    "react/referencia/TRAZABILIDAD_ORDERS.md",
    "react/referencia/sombra/sombra_orders.py",
    "react/plantillas/aplicacion/.env.example",
    "react/plantillas/aplicacion/api/package-lock.json",
    "react/plantillas/aplicacion/api/src/main.ts",
    "react/plantillas/aplicacion/api/src/oracle.service.ts",
    "react/plantillas/aplicacion/api/src/oracle-error.filter.ts",
    "react/plantillas/aplicacion/api/src/auth/auth.controller.ts",
    "react/plantillas/aplicacion/web/package-lock.json",
    "react/plantillas/aplicacion/web/LICENSE",
    "react/plantillas/aplicacion/web/src/lib/api.ts",
    "react/plantillas/aplicacion/web/src/routes/login.tsx",
    "react/plantillas/sombra_PLANTILLA.py",
    "react/plantillas/TRAZABILIDAD.md",
    "react/plantillas/PRUEBAS.md",
    "react/plantillas/PENDIENTES.md",
    "react/plantillas/MEJORAS_SEGURIDAD.md",
    "react/plantillas/PATRONES_NUEVOS.md",
    "sombra/lx_sombra.py",
    ".claude/skills/migrar-react/SKILL.md",
]
# Nada de la demo (cafetería) puede llegar a un cliente a través de la plantilla o la skill.
PROHIBIDAS = ["orders", "order_items", "pkg_orders", "pkg_pricing", "cafeter", "app_data", "statues", "formstoreact"]
EXCLUIDAS = {"node_modules", "dist", ".tanstack", "coverage"}


def test_archivos_del_motor():
    assert [a for a in ARCHIVOS if not (RAIZ / a).is_file()] == []


def test_skill_frontmatter():
    texto = SKILL.read_text(encoding="utf-8")
    assert texto.startswith("---\n")
    cabecera = texto.split("---", 2)[1]
    assert re.search(r"^name: migrar-react$", cabecera, re.M)
    assert re.search(r"^description: \S", cabecera, re.M)


def test_rutas_de_la_skill_existen():
    rutas = set()
    for doc in (SKILL, GUIA):
        rutas |= set(re.findall(r"`((?:react|sombra)/[^`\s<>*]+)`", doc.read_text(encoding="utf-8")))
    assert rutas
    assert sorted(r for r in rutas if not (RAIZ / r.rstrip("/")).exists()) == []


def test_plantilla_trazabilidad_compatible():
    md = (PLANTILLAS / "TRAZABILIDAD.md").read_text(encoding="utf-8")
    assert "TRIGGER:FORM.WHEN-NEW-FORM-INSTANCE" in ids_trazabilidad(md)


def _textos():
    for ruta in sorted(PLANTILLAS.rglob("*")):
        if ruta.is_file() and ruta.name != "LICENSE" and not EXCLUIDAS & set(ruta.relative_to(PLANTILLAS).parts):
            try:
                yield ruta, ruta.read_text(encoding="utf-8")
            except UnicodeDecodeError:  # imágenes y fuentes
                continue
    yield SKILL, SKILL.read_text(encoding="utf-8")


@pytest.mark.parametrize("palabra", PROHIBIDAS)
def test_plantilla_sin_cafeteria(palabra):
    assert [str(r.relative_to(RAIZ)) for r, t in _textos() if palabra in t.lower()] == []


def test_skill_parte_de_lo_generado():
    """La skill parte de planificar + generar y atiende solo TAREAS_IA.json (spec 2026-12-10 §5.1)."""
    s = SKILL.read_text(encoding="utf-8")
    for x in ("legacy-extractor planificar", "--destino react", "TAREAS_IA.json",
              "generado/TRAZABILIDAD_", "0 tareas", "nunca se edita"):
        assert x in s, x
