"""Fase aprender (paso 12f): de lo resuelto a mano a patrones del catálogo.

Diseño: docs/superpowers/specs/2026-12-10-verificar-aprender-design.md §6–§7. La firma y el caso de prueba de un
candidato salen solo de la forma normalizada (`firma.forma`), que no conserva nombres, mensajes ni literales: nada
del cliente llega a `patrones/`.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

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
