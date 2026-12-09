"""Resolución de la herencia entre formularios (objetos subclasificados).

frmf2xml no vuelca lo que un objeto subclasificado hereda sin cambios (p. ej. el texto de un
trigger): ese código vive en el módulo padre. Tras fusionar los artefactos, a cada trigger o
unidad de programa con `hereda_de` y sin código se le copia el código del padre si el padre está
en el modelo (`hereda_de.origen_codigo` dice de dónde salió; si allí está vacío, queda sin código);
si el padre o el objeto no están, queda en `no_extraido`.
Se recalcula en cada ejecución (depende de otros archivos: no va en la caché).
"""

from __future__ import annotations

from collections import Counter

from .model import Artefacto, Formulario, NoExtraido, Trigger, UnidadPrograma

_MAX_NIVELES = 5  # cadena padre -> abuelo...; evita ciclos


def _elementos(f: Formulario):
    yield from f.triggers
    yield from f.unidades_programa
    for b in f.bloques:
        yield from b.triggers
        for i in b.items:
            yield from i.triggers


def _buscar(padre: Formulario, objeto: str, clase: type) -> Trigger | UnidadPrograma | None:
    partes = objeto.upper().split(".")
    if len(partes) == 1:
        lista = padre.triggers if clase is Trigger else padre.unidades_programa
    else:
        bloque = next((b for b in padre.bloques if b.nombre.upper() == partes[0]), None)
        if bloque is None:
            return None
        if len(partes) == 2:
            lista = bloque.triggers
        else:
            item = next((i for i in bloque.items if i.nombre.upper() == partes[1]), None)
            lista = item.triggers if item is not None and len(partes) == 3 else []
    return next((e for e in lista if e.nombre.upper() == partes[-1] and isinstance(e, clase)), None)


def resolver_herencia(artefactos: list[Artefacto], avisos: list[str]) -> None:
    formularios = {a.nombre.upper(): a for a in artefactos if isinstance(a, Formulario)}
    resueltos, vacios, sin_fuente = 0, 0, Counter()
    for f in formularios.values():
        for e in _elementos(f):
            if e.hereda_de is None or e.codigo is not None:
                continue
            h, actual = e.hereda_de, e
            for _ in range(_MAX_NIVELES):
                padre = formularios.get(actual.hereda_de.modulo)
                encontrado = _buscar(padre, actual.hereda_de.objeto, type(e)) if padre is not None else None
                if encontrado is None or encontrado.codigo is not None or encontrado.hereda_de is None:
                    break
                actual = encontrado
            if encontrado is not None and (encontrado.codigo is not None or encontrado.hereda_de is None):
                # Con código: se copia. Sin código ni herencia: el trigger del padre está vacío
                # (frmf2xml no vuelca TriggerText vacío), así que el heredado también lo está.
                if encontrado.codigo is not None:
                    e.codigo = encontrado.codigo.model_copy(deep=True)
                    resueltos += 1
                else:
                    vacios += 1
                # Si el padre ya se resolvió desde su propio padre, se apunta al origen real del código.
                h.origen_codigo = (encontrado.hereda_de and encontrado.hereda_de.origen_codigo) or encontrado.origen
                continue
            ref = f"{actual.hereda_de.modulo}.{actual.hereda_de.objeto}"
            razon = (f"heredado de {ref}; fuente no disponible" if padre is None
                     else f"heredado de {ref}; el objeto no está en el módulo padre")
            e.no_extraido.append(NoExtraido(campo="codigo", razon=razon))
            sin_fuente[actual.hereda_de.modulo] += 1
    if resueltos or vacios or sin_fuente:
        detalle = ", ".join(f"{m} ({n})" for m, n in sorted(sin_fuente.items()))
        avisos.append(f"herencia: {resueltos} trigger(s)/unidad(es) con el código del módulo padre, {vacios} vacíos en el padre; "
                      f"{sum(sin_fuente.values())} sin resolver{': ' + detalle if detalle else ''}")
