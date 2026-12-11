"""Motor de migración a APEX (paso 11): archivos, skill y plantillas coherentes entre sí."""

import re
from pathlib import Path

from legacy_extractor.cobertura import ids_trazabilidad

RAIZ = Path(__file__).resolve().parents[1]
SKILL = RAIZ / ".claude" / "skills" / "migrar-apex" / "SKILL.md"
GUIA = RAIZ / "apex" / "GUIA_MIGRACION_APEX.md"
ARCHIVOS = [
    "apex/README.md",
    "apex/GUIA_MIGRACION_APEX.md",
    "apex/referencia/equivalencias.md",
    "apex/referencia/convenciones.md",
    "apex/referencia/seguridad.md",
    "apex/plantillas/TRAZABILIDAD.md",
    "apex/plantillas/PRUEBAS.md",
    "apex/plantillas/PENDIENTES.md",
    "apex/plantillas/MEJORAS_SEGURIDAD.md",
    "react/README.md",
    ".claude/skills/migrar-apex/SKILL.md",
]


def test_archivos_del_motor():
    assert [a for a in ARCHIVOS if not (RAIZ / a).is_file()] == []


def test_skill_frontmatter():
    texto = SKILL.read_text(encoding="utf-8")
    assert texto.startswith("---\n")
    cabecera = texto.split("---", 2)[1]
    assert re.search(r"^name: migrar-apex$", cabecera, re.M)
    assert re.search(r"^description: \S", cabecera, re.M)


def test_rutas_de_la_skill_existen():
    rutas = set()
    for doc in (SKILL, GUIA):
        rutas |= set(re.findall(r"`(apex/[^`\s<>*]+)`", doc.read_text(encoding="utf-8")))
    assert rutas
    assert sorted(r for r in rutas if not (RAIZ / r.rstrip("/")).exists()) == []


def test_plantilla_trazabilidad_compatible():
    md = (RAIZ / "apex/plantillas/TRAZABILIDAD.md").read_text(encoding="utf-8")
    assert "TRIGGER:FORM.WHEN-NEW-FORM-INSTANCE" in ids_trazabilidad(md)


def test_skill_apex_parte_de_lo_generado():
    """La skill parte de planificar + generar --destino apex y atiende solo TAREAS_IA.json (spec 2026-12-10 §5.4)."""
    s = SKILL.read_text(encoding="utf-8")
    for x in ("legacy-extractor planificar", "--destino apex", "TAREAS_IA.json", "_manual_pkg",
              "generado/TRAZABILIDAD_", "0 tareas", "nunca se edita", "scripts/apex.sh subir"):
        assert x in s, x
