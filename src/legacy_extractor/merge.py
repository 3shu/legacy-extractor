"""Fusión campo a campo de artefactos con el mismo id que vienen de varias fuentes (paso 7).

Regla: la base es la fuente de mayor confianza (a igual confianza: XML oficial > .pld > XML de reportes >
BD > binario, y luego el archivo). Recorre la base y la otra fuente a la vez:
- Valor distinto en ambas -> se queda el de la base y se registra una `Discrepancia` en el elemento.
- Valor solo en la otra fuente -> se toma y se registra como discrepancia (elegida la otra fuente, descartado None).
- Listas de elementos: se emparejan por (nombre, ámbito, tipo). Un elemento que solo trae la otra fuente se
  agrega con su propio origen y confianza; uno que solo trae la base queda como discrepancia en el padre.
- El código se compara por texto, sin el espacio final (los hallazgos se derivan de él).
Los riesgos no se fusionan: se recalculan después (analysis/riesgos.py).
"""

from __future__ import annotations

import json

from pydantic import BaseModel

from .model import RANGO_CONFIANZA, Artefacto, Codigo, Discrepancia, Elemento

ORDEN_FUENTE = {"xml_oficial": 0, "pld": 1, "xml_reportes": 2, "bd": 3, "binario": 4}
_NO_SE_COMPARAN = {"nombre", "origen", "confianza", "no_extraido", "discrepancias", "fuentes_usadas", "riesgos", "id", "tipo"}


def _vacio(v) -> bool:
    return v is None or v == [] or v == {}


def _texto(v) -> str | None:
    if v is None or isinstance(v, str):
        return v
    if isinstance(v, BaseModel):
        return v.model_dump_json()
    if isinstance(v, list):
        return json.dumps([x.model_dump(mode="json") if isinstance(x, BaseModel) else x for x in v], ensure_ascii=False)
    return json.dumps(v, ensure_ascii=False)


def _clave(e: Elemento) -> tuple:
    return e.nombre, getattr(e, "ambito", None), getattr(e, "tipo", None)


class _Fusion:
    def __init__(self):
        self.n = 0

    def discrepancia(self, elem: Elemento, campo: str, elegido, f_elegida, descartado, f_descartada) -> None:
        self.n += 1
        elem.discrepancias.append(Discrepancia(
            campo=campo, fuente_elegida=f_elegida, valor_elegido=_texto(elegido),
            fuente_descartada=f_descartada, valor_descartado=_texto(descartado),
        ))

    def elemento(self, base: Elemento, otro: Elemento) -> None:
        fb, fo = base.origen.fuente, otro.origen.fuente
        for campo in type(base).model_fields:
            if campo in _NO_SE_COMPARAN:
                continue
            vb, vo = getattr(base, campo), getattr(otro, campo)
            if _vacio(vo):
                continue
            if isinstance(vb, list) and vb and isinstance(vb[0], Elemento):
                self.lista(base, campo, vb, vo)
            elif _vacio(vb):
                setattr(base, campo, vo)
                if not (isinstance(vo, list) and isinstance(vo[0], Elemento)):
                    self.discrepancia(base, campo, vo, fo, None, fb)
            elif isinstance(vb, Elemento):
                self.elemento(vb, vo)
            elif isinstance(vb, Codigo):
                if vb.texto.rstrip() != vo.texto.rstrip():  # el espacio final no cambia el código (.pll lo guarda, .pld no)
                    self.discrepancia(base, campo, vb.texto, fb, vo.texto, fo)
            elif isinstance(vb, dict):
                for k, v in vo.items():
                    if k not in vb:
                        vb[k] = v
                        self.discrepancia(base, f"{campo}.{k}", v, fo, None, fb)
                    elif vb[k] != v:
                        self.discrepancia(base, f"{campo}.{k}", vb[k], fb, v, fo)
            elif vb != vo:
                self.discrepancia(base, campo, vb, fb, vo, fo)

    def lista(self, padre: Elemento, campo: str, lb: list, lo: list) -> None:
        originales = list(lb)
        por_clave: dict[tuple, list[Elemento]] = {}
        for e in originales:
            por_clave.setdefault(_clave(e), []).append(e)
        usados: set[int] = set()
        for o in lo:
            candidatos = [e for e in por_clave.get(_clave(o), []) if id(e) not in usados]
            if candidatos:
                usados.add(id(candidatos[0]))
                self.elemento(candidatos[0], o)
            else:
                lb.append(o)  # solo lo trae la otra fuente: conserva su origen y confianza
        for e in originales:
            if id(e) not in usados:
                self.discrepancia(padre, f"{campo}[{e.nombre}]", "presente", e.origen.fuente, None, lo[0].origen.fuente)


def fusionar(artefactos: list[Artefacto], avisos: list[str]) -> tuple[list[Artefacto], dict[str, list[str]]]:
    """Un artefacto por id, ordenados por id; y los archivos de origen de cada uno."""
    grupos: dict[str, list[Artefacto]] = {}
    for a in artefactos:
        grupos.setdefault(a.id, []).append(a)
    salida, archivos = [], {}
    for id_, grupo in sorted(grupos.items()):
        grupo.sort(key=lambda a: (-RANGO_CONFIANZA[a.confianza], ORDEN_FUENTE.get(a.origen.fuente, 9), a.origen.archivo))
        base = grupo[0]
        fuentes = set(base.fuentes_usadas or [base.origen.fuente])
        for otro in grupo[1:]:
            f = _Fusion()
            f.elemento(base, otro)
            fuentes |= set(otro.fuentes_usadas or [otro.origen.fuente])
            avisos.append(
                f"{id_}: dos fuentes ({base.origen.archivo}, {otro.origen.archivo}); base {base.origen.fuente} "
                f"(confianza {base.confianza}), {f.n} discrepancias"
            )
        base.fuentes_usadas = sorted(fuentes, key=lambda x: ORDEN_FUENTE.get(x, 9))
        archivos[id_] = [a.origen.archivo for a in grupo]
        salida.append(base)
    return salida, archivos
