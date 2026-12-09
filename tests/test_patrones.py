"""Ejecuta el catálogo entero (patrones/) contra sus casos sintéticos de patrones/pruebas/<id>/.

Cada caso: entrada.pls (debe reconocerse con ese patrón, buscando en TODO el catálogo, así se detectan
patrones que se pisan), esperado.json ({elemento, nivel, patron, ambito opcional}) y opcional no_coincide.pls
(no debe dar ese patrón). El formulario de prueba tiene como ítems (no de base de datos) los :BLOQUE.ITEM de entrada.pls.
"""

import json
import re
from pathlib import Path

import pytest

from legacy_extractor.model import Bloque, Codigo, Formulario, Item, Origen, Trigger, UnidadPrograma
from legacy_extractor.patrones.catalogo import cargar
from legacy_extractor.patrones.clasificar import _Contexto, clasificar_elemento
from legacy_extractor.plsql.analyzer import analizar

CATALOGO = Path(__file__).resolve().parents[1] / "patrones"
CASOS = sorted(p.name for p in (CATALOGO / "pruebas").iterdir())
PATRONES = cargar(CATALOGO)
ORIGEN = Origen(fuente="xml_oficial", archivo="x.xml")


def elemento(esperado: dict, texto: str):
    codigo = Codigo(texto=texto, lineas=texto.count("\n") + 1, hallazgos=analizar(texto))
    if esperado["elemento"].startswith("unidad:"):
        return UnidadPrograma(nombre="U", tipo=esperado["elemento"].split(":")[1], codigo=codigo, origen=ORIGEN, confianza="alta")
    return Trigger(nombre=esperado["elemento"], nivel=esperado["nivel"], ambito=esperado.get("ambito", "F"), codigo=codigo, origen=ORIGEN, confianza="alta")


def formulario(texto: str) -> Formulario:
    bloques: dict[str, set[str]] = {}
    for b, i in re.findall(r":(\w+)\.(\w+)", texto.upper()):
        bloques.setdefault(b, set()).add(i)
    return Formulario(id="formulario:F", nombre="F", origen=ORIGEN, confianza="alta", bloques=[
        Bloque(nombre=b, origen=ORIGEN, confianza="alta",
               items=[Item(nombre=i, tipo="texto", es_base_datos=False, origen=ORIGEN, confianza="alta") for i in sorted(its)])
        for b, its in sorted(bloques.items()) if b not in ("GLOBAL", "SYSTEM", "PARAMETER")])


def clasificar(esperado, texto):
    entrada = (CATALOGO / "pruebas" / esperado["patron"].split("@")[0] / "entrada.pls").read_text(encoding="utf-8")
    ctx = _Contexto(formulario(entrada), frozenset())
    return clasificar_elemento(elemento(esperado, texto), esperado["nivel"], PATRONES, ctx)


def test_todo_patron_tiene_caso():
    assert sorted(p.id for p in PATRONES) == CASOS


@pytest.mark.parametrize("caso", CASOS)
def test_caso(caso):
    carpeta = CATALOGO / "pruebas" / caso
    esperado = json.loads((carpeta / "esperado.json").read_text(encoding="utf-8"))
    r = clasificar(esperado, (carpeta / "entrada.pls").read_text(encoding="utf-8"))
    assert r.get("patron") == esperado["patron"], r
    if (carpeta / "no_coincide.pls").exists():
        r = clasificar(esperado, (carpeta / "no_coincide.pls").read_text(encoding="utf-8"))
        assert r.get("patron") != esperado["patron"], r
