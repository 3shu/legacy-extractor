"""Ejecuta el catálogo entero (patrones/) contra sus casos sintéticos de patrones/pruebas/<id>/.

Cada caso: entrada.pls (debe reconocerse con ese patrón, buscando en TODO el catálogo, así se detectan
patrones que se pisan), esperado.json ({elemento, nivel, patron, ambito opcional}) y opcional no_coincide.pls
(no debe dar ese patrón). El formulario de prueba tiene como ítems (no de base de datos) los :BLOQUE.ITEM de entrada.pls.
"""

from pathlib import Path

import pytest

from legacy_extractor.patrones.aprender import probar_caso
from legacy_extractor.patrones.catalogo import cargar

CATALOGO = Path(__file__).resolve().parents[1] / "patrones"
CASOS = sorted(p.name for p in (CATALOGO / "pruebas").iterdir())
PATRONES = cargar(CATALOGO)


def test_todo_patron_tiene_caso():
    assert sorted(p.id for p in PATRONES) == CASOS


@pytest.mark.parametrize("caso", CASOS)
def test_caso(caso):
    assert probar_caso(CATALOGO / "pruebas" / caso, PATRONES) is None
