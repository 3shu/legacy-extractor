"""Fase aprender (paso 12f): de lo resuelto a mano a patrones del catálogo.

Diseño: docs/superpowers/specs/2026-12-10-verificar-aprender-design.md §6–§7. La firma y el caso de prueba de un
candidato salen solo de la forma normalizada (`firma.forma`), que no conserva nombres, mensajes ni literales: nada
del cliente llega a `patrones/`.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from ..model import Bloque, Codigo, Formulario, Item, Origen, Trigger, UnidadPrograma
from ..plsql.analyzer import analizar
from .catalogo import ErrorCatalogo, Patron, cargar
from .firma import ErrorFirma, coincidir, compilar, forma

# token de la forma → (prefijo en la firma, sufijo de tipo, texto sintético con {n})
_HUECOS = {"ID": ("i", "", "v{n}"), ":B": ("b", ":bind", ":b{n}.c{n}"),
           "'S'": ("s", ":cadena", "'texto{n}'"), "N": ("n", ":numero", "{n}")}


def _recorrer(forma: str, hueco) -> list[str]:
    cuenta: dict[str, int] = {}
    salida = []
    for t in forma.split(" "):
        if t in _HUECOS:
            cuenta[t] = cuenta.get(t, 0) + 1
            salida.append(hueco(t, cuenta[t]))
        else:
            salida.append(t)
    return salida


def firma_desde_forma(forma: str) -> str:
    """Firma que reconoce exactamente esa forma: ID → {iN}, :B → {bN:bind}, 'S' → {sN:cadena}, N → {nN:numero}."""
    # ponytail: reconoce solo la forma vista; ampliarla (opcionales, listas) lo hace una persona antes de promover
    return " ".join(_recorrer(forma, lambda t, n: "{%s%d%s}" % (_HUECOS[t][0], n, _HUECOS[t][1])))


def entrada_sintetica(forma: str) -> str:
    """Código de prueba con esa forma (v1, :b1.c1, 'texto1', 1), una sentencia por línea."""
    texto = " ".join(_recorrer(forma, lambda t, n: _HUECOS[t][2].format(n=n)))
    return texto.replace(" ; ", " ;\n").rstrip() + "\n"


# ---------------------------------------------------------------------------- proponer

_ESTANDAR = ("WHEN-", "KEY-", "PRE-", "POST-", "ON-")
LEEME = """# Candidatos a patrón

Los escribe `legacy-extractor patrones proponer` desde lo resuelto a mano (filas `migrado` de
`<MÓDULO>/TRAZABILIDAD_<FORM>.md`) que el catálogo no reconoce. Se borran y reescriben en cada ejecución; no van a git.

Cada candidato sale solo de la forma normalizada: firma exacta y caso sintético, sin código ni nombres del cliente.
Para promover uno: elegir `id` definitivo, redactar `descripcion` y `destinos` (sin `PENDIENTE`), revisar `categoria`
y, si conviene, ampliar la firma y añadir `pruebas/no_coincide.pls`; luego
`legacy-extractor patrones promover <cid> --capa base|acselx`.
"""


def _aplica_a(nombres: Counter, niveles: Counter, unidades: Counter) -> tuple[dict, bool]:
    """aplica_a del candidato y si se omitieron triggers con nombre propio (sin prefijo estándar de Forms)."""
    if unidades:
        return {"unidades": sorted(unidades)}, False
    estandar = sorted(n for n in nombres if n.startswith(_ESTANDAR))
    return {"triggers": estandar, "nivel": sorted(niveles)}, len(estandar) < len(nombres)


def _resueltos(destino_dir: Path) -> set[tuple[str, str]]:
    """(FORMULARIO, id) de las filas `migrado` de las trazabilidades a mano por formulario."""
    from ..verificar import _estado, filas

    r = set()
    for ruta in sorted(destino_dir.glob("*/TRAZABILIDAD_*.md")):
        form = ruta.stem.removeprefix("TRAZABILIDAD_").upper()
        r |= {(form, i) for i, (_, e) in filas(ruta.read_text(encoding="utf-8")).items() if _estado(e) == "migrado"}
    return r


def proponer(salida: Path, destino_dir: Path, catalogo: Path) -> list[dict]:
    """Escribe catalogo/candidatos/ (borrándolo antes) y devuelve los candidatos en el orden escrito."""
    from .clasificar import _cargar_modelo, _elementos

    resueltos = _resueltos(destino_dir)
    formas: dict[str, dict] = defaultdict(lambda: {"formularios": set(), "elementos": 0, "lineas": 0, "a_mano": 0,
                                                    "nombres": Counter(), "niveles": Counter(), "unidades": Counter()})
    if resueltos:
        formularios, _ = _cargar_modelo(salida)
        for f in formularios:
            ruta = salida / "clasificacion" / f"{f.nombre}.json"
            clas = json.loads(ruta.read_text(encoding="utf-8"))["elementos"] if ruta.is_file() else {}
            for id_, e, nivel in _elementos(f):
                id_ = id_.upper()
                if clas.get(id_, {}).get("estado") != "no_reconocido" or e.codigo is None:
                    continue
                fo = formas[forma(e.codigo.texto)]
                fo["formularios"].add(f.nombre)
                fo["elementos"] += 1
                fo["lineas"] += e.codigo.lineas
                fo["a_mano"] += (f.nombre.upper(), id_) in resueltos
                if nivel == "unidad":
                    fo["unidades"][e.tipo] += 1
                else:
                    fo["nombres"][e.nombre.upper()] += 1
                    fo["niveles"][nivel] += 1
    salida_c = catalogo / "candidatos"
    shutil.rmtree(salida_c, ignore_errors=True)
    salida_c.mkdir(parents=True)
    (salida_c / "LEEME.md").write_text(LEEME, encoding="utf-8")
    elegidas = sorted(((k, v) for k, v in formas.items() if v["a_mano"]), key=lambda kv: (-len(kv[1]["formularios"]) * kv[1]["lineas"], kv[0]))
    hechos = []
    for fo, v in elegidas:
        cid = "c_" + hashlib.sha256(fo.encode()).hexdigest()[:8]
        aplica, omitidos = _aplica_a(v["nombres"], v["niveles"], v["unidades"])
        firma_txt, entrada = firma_desde_forma(fo), entrada_sintetica(fo)
        try:
            ok = coincidir(compilar(firma_txt), entrada)[0] is not None
        except ErrorFirma:
            ok = False
        if not ok or not (aplica.get("triggers") or aplica.get("unidades")):
            print(f"AVISO: candidato {cid} omitido ({'firma no válida' if not ok else 'solo triggers con nombre propio'})", file=sys.stderr)
            continue
        evidencia = {"formularios": len(v["formularios"]), "elementos": v["elementos"], "lineas": v["lineas"], "resueltos_a_mano": v["a_mano"]}
        doc = {"id": cid, "version": 1, "estado": "candidato", "categoria": "mecanico",
               "descripcion": "PENDIENTE" + (" (se omitieron triggers con nombre propio)" if omitidos else ""),
               "aplica_a": aplica, "firma": firma_txt, "destinos": {"react": "PENDIENTE", "apex": "PENDIENTE"},
               "evidencia": evidencia}
        if v["unidades"]:
            esperado = {"elemento": f"unidad:{v['unidades'].most_common(1)[0][0]}", "nivel": "unidad"}
        else:
            nombre = next(n for n, _ in v["nombres"].most_common() if n.startswith(_ESTANDAR))
            esperado = {"elemento": nombre, "nivel": v["niveles"].most_common(1)[0][0]}
        c = salida_c / cid
        (c / "pruebas").mkdir(parents=True)
        (c / f"{cid}.yaml").write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=1000), encoding="utf-8")
        (c / "pruebas/entrada.pls").write_text(entrada, encoding="utf-8")
        (c / "pruebas/esperado.json").write_text(json.dumps({**esperado, "patron": f"{cid}@1"}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        hechos.append({"cid": cid, "forma": fo, **evidencia})
    return hechos


# ---------------------------------------------------------------------------- casos de prueba y promover

_ORIGEN_PRUEBA = Origen(fuente="xml_oficial", archivo="x.xml")


def _elemento_prueba(esperado: dict, texto: str) -> Trigger | UnidadPrograma:
    codigo = Codigo(texto=texto, lineas=texto.count("\n") + 1, hallazgos=analizar(texto))
    if esperado["elemento"].startswith("unidad:"):
        return UnidadPrograma(nombre="U", tipo=esperado["elemento"].split(":")[1], codigo=codigo, origen=_ORIGEN_PRUEBA, confianza="alta")
    return Trigger(nombre=esperado["elemento"], nivel=esperado["nivel"], ambito=esperado.get("ambito", "F"), codigo=codigo,
                   origen=_ORIGEN_PRUEBA, confianza="alta")


def _formulario_prueba(texto: str) -> Formulario:
    """Formulario cuyos ítems (no de base de datos) son los :BLOQUE.ITEM del texto."""
    bloques: dict[str, set[str]] = {}
    for b, i in re.findall(r":(\w+)\.(\w+)", texto.upper()):
        bloques.setdefault(b, set()).add(i)
    return Formulario(id="formulario:F", nombre="F", origen=_ORIGEN_PRUEBA, confianza="alta", bloques=[
        Bloque(nombre=b, origen=_ORIGEN_PRUEBA, confianza="alta",
               items=[Item(nombre=i, tipo="texto", es_base_datos=False, origen=_ORIGEN_PRUEBA, confianza="alta") for i in sorted(its)])
        for b, its in sorted(bloques.items()) if b not in ("GLOBAL", "SYSTEM", "PARAMETER")])


def probar_caso(carpeta: Path, patrones: list[Patron]) -> str | None:
    """None si entrada.pls da el patrón de esperado.json (buscando en todos) y no_coincide.pls no; si no, el motivo."""
    from .clasificar import _Contexto, clasificar_elemento

    esperado = json.loads((carpeta / "esperado.json").read_text(encoding="utf-8"))
    entrada = (carpeta / "entrada.pls").read_text(encoding="utf-8")
    ctx = _Contexto(_formulario_prueba(entrada), frozenset())
    r = clasificar_elemento(_elemento_prueba(esperado, entrada), esperado["nivel"], patrones, ctx)
    if r.get("patron") != esperado["patron"]:
        return f"{carpeta.name}: entrada.pls da {r.get('patron') or r.get('razon')}, se esperaba {esperado['patron']}"
    if (otro := carpeta / "no_coincide.pls").exists():
        texto = otro.read_text(encoding="utf-8")
        if clasificar_elemento(_elemento_prueba(esperado, texto), esperado["nivel"], patrones, ctx).get("patron") == esperado["patron"]:
            return f"{carpeta.name}: no_coincide.pls también da {esperado['patron']}"
    return None


class ErrorPromover(Exception):
    """El candidato no puede pasar al catálogo; no se ha movido nada."""


def _aplicar(catalogo: Path, cid: str, doc: dict, capa: str, grupo: str, anterior: Path | None) -> Path:
    c = catalogo / "candidatos" / cid
    destino = catalogo / capa / grupo / f"{doc['id']}.yaml"
    if anterior is not None:
        anterior.unlink()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=1000), encoding="utf-8")
    pruebas = catalogo / "pruebas" / doc["id"]
    shutil.rmtree(pruebas, ignore_errors=True)
    shutil.copytree(c / "pruebas", pruebas)
    esperado = json.loads((pruebas / "esperado.json").read_text(encoding="utf-8"))
    esperado["patron"] = f"{doc['id']}@{doc['version']}"
    (pruebas / "esperado.json").write_text(json.dumps(esperado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.rmtree(c)
    return destino


def promover(cid: str, capa: str, catalogo: Path, grupo: str | None = None) -> Path:
    """Pasa el candidato al catálogo (estado verificado) si su YAML es válido, sin PENDIENTE y todos los casos pasan."""
    ruta = catalogo / "candidatos" / cid / f"{cid}.yaml"
    if not ruta.is_file():
        raise ErrorPromover(f"No existe {ruta}")
    if capa not in ("base", "acselx"):
        raise ErrorPromover("capa debe ser base o acselx")
    doc = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    textos = [str(doc.get("descripcion", ""))] + [str(v) for v in (doc.get("destinos") or {}).values()]
    if not doc.get("destinos") or any("PENDIENTE" in t for t in textos):
        raise ErrorPromover(f"{ruta}: quedan textos PENDIENTE en descripcion o destinos")
    anterior = next(iter(sorted((catalogo / capa).rglob(f"{doc.get('id')}.yaml"))), None)
    if anterior is not None:
        doc["version"] = yaml.safe_load(anterior.read_text(encoding="utf-8"))["version"] + 1
        grupo = grupo or anterior.parent.relative_to(catalogo / capa).as_posix()
    else:
        doc["version"] = 1
    doc["estado"] = "verificado"
    doc.pop("evidencia", None)
    grupo = grupo or "aprendidos"
    with tempfile.TemporaryDirectory() as tmp:  # se prueba en una copia: si algo falla, el catálogo no cambia
        copia = Path(tmp) / "patrones"
        shutil.copytree(catalogo, copia)
        try:
            _aplicar(copia, cid, doc, capa, grupo, None if anterior is None else copia / anterior.relative_to(catalogo))
            patrones = cargar(copia)
        except (ErrorCatalogo, KeyError, TypeError) as e:
            raise ErrorPromover(f"{ruta}: {e}") from None
        for caso in sorted((copia / "pruebas").iterdir()):
            if motivo := probar_caso(caso, patrones):
                raise ErrorPromover(motivo)
    return _aplicar(catalogo, cid, doc, capa, grupo, anterior)
