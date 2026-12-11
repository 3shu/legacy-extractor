"""Fase clasificar: cada trigger y unidad de programa de los formularios → patrón del catálogo o razón.

Entrada: <salida>/modelo (de `todo`/`analizar`) y los manifiestos de <salida>/migracion (módulo de cada formulario).
Salida (se borra y reescribe; sin fechas): <salida>/clasificacion/<FORM>.json, resumen.json y RESUMEN.md.

Estados de un elemento:
- reconocido      patrón@versión + capturas
- no_reconocido   razón: restriccion, usa_builtin_alto_riesgo, patron_parcial o sin_patron
                  (un built-in de riesgo alto solo se acepta si la firma lo nombra: una captura genérica no basta)
- heredado        el código viene del módulo padre (herencia.py): se clasifica en el padre y aquí se referencia;
                  no cuenta en los totales (contaría dos veces)
- sin_codigo      trigger vacío en el propio formulario (no cuenta)
- no_extraido     sin código porque no se pudo extraer (cuenta aparte)
"""

from __future__ import annotations

import json
import shutil
from collections import Counter, defaultdict
from fnmatch import fnmatchcase
from pathlib import Path

from ..cobertura import _triggers
from ..model import ADAPTADOR_DOCUMENTO, Bloque, Formulario, ObjetoBD, Trigger, UnidadPrograma
from ..plsql.lexer import significativos
from .catalogo import Patron
from .firma import coincidir, forma

FORMATO = "1"
_MIN_PARCIAL = 3  # tokens cubiertos para informar patron_parcial en lugar de sin_patron
_TOP_FORMAS = 30


def _elementos(f: Formulario):
    """(id de cobertura, elemento, nivel) en el orden del modelo."""
    def con_ids(ts: list[Trigger], nivel: str):
        return zip(_triggers(ts), ts, [nivel] * len(ts))

    yield from con_ids(f.triggers, "formulario")
    for b in f.bloques:
        yield from con_ids(b.triggers, "bloque")
        for i in b.items:
            yield from con_ids(i.triggers, "item")
    for u in f.unidades_programa:
        yield f"unidad:{u.nombre}", u, "unidad"


def _id_en_padre(e: Trigger | UnidadPrograma) -> str:
    h = e.hereda_de
    if isinstance(e, UnidadPrograma):
        return f"formulario:{h.modulo}#UNIDAD:{h.objeto}".upper()
    partes = h.objeto.split(".")
    ambito = ".".join(partes[:-1]) if len(partes) > 1 else h.modulo
    return f"formulario:{h.modulo}#TRIGGER:{ambito}.{partes[-1]}".upper()


class _Contexto:
    def __init__(self, f: Formulario, tablas: frozenset[str]):
        self.items = {f"{b.nombre}.{i.nombre}".upper(): i for b in f.bloques for i in b.items}
        self.tablas = tablas

    def restriccion(self, nombre: str, valores: list[str], ambito: str | None) -> str | None:
        """Texto del fallo o None si se cumple. `ambito` = BLOQUE o BLOQUE.ITEM del trigger (None en unidades)."""
        partes = (ambito or "").upper().split(".")
        for v in valores:
            clave = v.lstrip(":").upper()
            item = self.items.get(clave)
            match nombre:
                case "item_no_base_datos":
                    ok = item is None or not item.es_base_datos
                case "item_existe":
                    ok = item is not None
                case "item_del_bloque":
                    ok = item is not None and clave.split(".")[0] == partes[0]
                case "item_actual":
                    ok = len(partes) == 2 and clave == ".".join(partes)
                case _:  # tabla_existe: sin instantánea de BD no se comprueba
                    ok = not self.tablas or v.upper().split(".")[-1] in self.tablas
            if not ok:
                return f"restriccion: {nombre} {v}"
        return None


def clasificar_elemento(e: Trigger | UnidadPrograma, nivel: str, patrones: list[Patron], ctx: _Contexto) -> dict:
    toks = significativos(e.codigo.texto)
    es_unidad = isinstance(e, UnidadPrograma)
    nombre = e.nombre.upper()
    parcial: tuple[int, str] | None = None
    fallo_restriccion = None
    alto = {h.simbolo.upper() for h in e.codigo.hallazgos if h.riesgo == "alto"}
    alto_rechazo = False
    for p in patrones:
        if es_unidad:
            if e.tipo not in p.unidades:
                continue
        elif nivel not in p.niveles or not any(fnmatchcase(nombre, t) for t in p.triggers):
            continue
        for firma in p.firmas:
            capt, lejos = coincidir(firma, toks)
            if capt is None:
                if lejos >= _MIN_PARCIAL and (parcial is None or lejos > parcial[0]):
                    parcial = (lejos, p.ref)
                continue
            if alto - firma.nombrados():
                alto_rechazo = True
                continue
            fallo = next((r for n, c in p.restricciones
                          if (r := ctx.restriccion(n, capt[c] if isinstance(capt[c], list) else [capt[c]],
                                                   None if es_unidad else e.ambito))), None)
            if fallo:
                fallo_restriccion = fallo_restriccion or f"{fallo} ({p.ref})"
                continue
            return {"estado": "reconocido", "patron": p.ref, "categoria": p.categoria, "capturas": capt}
    if fallo_restriccion:
        razon = fallo_restriccion
    elif alto_rechazo or alto:
        razon = f"usa_builtin_alto_riesgo: {', '.join(sorted(alto))}"
    elif parcial and parcial[0] < len(toks):
        razon = f"patron_parcial: {parcial[1]}, token {parcial[0] + 1}"
    else:
        razon = "sin_patron"
    return {"estado": "no_reconocido", "razon": razon}


# ---------------------------------------------------------------------------- arquetipos


def _llama_rutina(b: Bloque) -> bool:
    """Bloque sin datos con algún botón que llama una rutina (unidad, librería o BD): parámetros + proceso."""
    return any(h.categoria == "llamada" for i in b.items if i.tipo == "boton"
               for t in i.triggers if t.codigo for h in t.codigo.hallazgos)


def arquetipo_bloque(b: Bloque, f: Formulario) -> str:
    fd = b.fuente_datos
    # Sin nombre de tabla no hay datos aunque DatabaseBlock sea true (valor por defecto en bloques de botones).
    if fd is not None and fd.tipo in ("tabla", "vista", "from_query", "procedimiento") and (fd.nombre or fd.texto):
        if any(r.bloque_maestro == b.nombre or r.bloque_detalle == b.nombre for r in f.relaciones):
            return "maestro_detalle"
        if not (b.permite_insercion or b.permite_actualizacion or b.permite_borrado):
            return "consulta"
        return "crud_tabla"
    return "parametros_proceso" if _llama_rutina(b) else "control"


def arquetipo_formulario(f: Formulario, bloques: dict[str, str]) -> str:
    datos = {a for a in bloques.values() if a not in ("control", "parametros_proceso")}
    reporte = bool(f.objetos_reporte) or any(
        h.simbolo.upper() in ("RUN_PRODUCT", "RUN_REPORT_OBJECT") for _, e, _ in _elementos(f) if e.codigo for h in e.codigo.hallazgos)
    if not datos:
        if reporte:
            return "lanzador_reporte"
        return "parametros_proceso" if "parametros_proceso" in bloques.values() else "otro"
    if "maestro_detalle" in datos:
        return "maestro_detalle"
    if len(datos) == 1:
        return datos.pop()
    return "mixto"


# ---------------------------------------------------------------------------- ejecución


def _modulos(salida: Path) -> dict[str, str]:
    asignacion = {}
    for m in sorted((salida / "migracion").glob("manifiesto_*.json")):
        for a in json.loads(m.read_text(encoding="utf-8")).get("artefactos", []):
            asignacion[a["id"]] = a["modulo"]
    return asignacion


def _cargar_modelo(salida: Path) -> tuple[list[Formulario], frozenset[str]]:
    formularios, tablas = [], set()
    for ruta in sorted((salida / "modelo").glob("*/*.json")):
        if ruta.parent.name not in ("formulario", "objeto_bd"):
            continue
        a = ADAPTADOR_DOCUMENTO.validate_json(ruta.read_text(encoding="utf-8")).artefacto
        if isinstance(a, Formulario):
            formularios.append(a)
        elif isinstance(a, ObjetoBD) and a.tipo_objeto in ("tabla", "vista", "sinonimo"):
            tablas.add(a.nombre.upper())
    return formularios, frozenset(tablas)


def clasificar(salida: Path, patrones: list[Patron]) -> dict:
    if not (salida / "modelo").is_dir():
        raise FileNotFoundError(f"No existe {salida / 'modelo'}: ejecute antes `todo` o `analizar`")
    formularios, tablas = _cargar_modelo(salida)
    modulos = _modulos(salida)
    docs: dict[str, dict] = {}
    formas: dict[str, dict] = defaultdict(lambda: {"elementos": 0, "lineas": 0, "formularios": set(), "nombres": Counter()})
    for f in formularios:
        ctx = _Contexto(f, tablas)
        elementos = {}
        for id_, e, nivel in _elementos(f):
            r: dict = {"tipo": "unidad" if nivel == "unidad" else "trigger", "nombre": e.nombre, "lineas": e.codigo.lineas if e.codigo else 0}
            if e.hereda_de is not None and e.hereda_de.origen_codigo is not None:
                r.update(estado="heredado", heredado_de=_id_en_padre(e))
            elif e.codigo is None:
                r.update(estado="no_extraido", razon="; ".join(n.razon for n in e.no_extraido)) if e.no_extraido else r.update(estado="sin_codigo")
            else:
                r.update(clasificar_elemento(e, nivel, patrones, ctx))
                if r["estado"] == "no_reconocido":
                    fo = formas[forma(e.codigo.texto)]
                    fo["elementos"] += 1
                    fo["lineas"] += e.codigo.lineas
                    fo["formularios"].add(f.nombre)
                    fo["nombres"][e.nombre.upper()] += 1
            elementos[id_.upper()] = r
        bloques = {b.nombre: arquetipo_bloque(b, f) for b in f.bloques}
        docs[f.id.upper()] = {
            "formato_clasificacion": FORMATO,
            "formulario": f.id,
            "modulo": modulos.get(f.id, "SIN_MODULO"),
            "arquetipo": arquetipo_formulario(f, bloques),
            "bloques": bloques,
            "elementos": elementos,
        }
    # Heredados: resultado del padre (siguiendo cadenas).
    for d in docs.values():
        for r in d["elementos"].values():
            if r["estado"] != "heredado":
                continue
            ref, vistos = r["heredado_de"], set()
            while ref and ref not in vistos:
                vistos.add(ref)
                form, _, elem = ref.partition("#")
                padre = docs.get(form, {}).get("elementos", {}).get(elem)
                if padre is None:
                    r["resultado_padre"] = "no_encontrado"
                    break
                if padre["estado"] != "heredado":
                    r["resultado_padre"] = padre.get("patron") or padre["estado"]
                    break
                ref = padre["heredado_de"]
    return _escribir(salida, docs, formas, patrones)


def _vacio() -> dict:
    return {"total": 0, "reconocidos": 0, "mecanico": 0, "delegacion": 0, "lineas": 0, "lineas_reconocidas": 0}


def _pct(a: int, b: int) -> float:
    return round(100 * a / b, 1) if b else 0.0


def _escribir(salida: Path, docs: dict[str, dict], formas: dict, patrones: list[Patron]) -> dict:
    destino = salida / "clasificacion"
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    por_modulo: dict[str, dict[str, dict]] = defaultdict(lambda: {"triggers": _vacio(), "unidades": _vacio()})
    estados = Counter()
    razones = Counter()
    uso = Counter()
    arq_form, arq_bloque = Counter(), Counter()
    for fid in sorted(docs):
        d = docs[fid]
        (destino / f"{fid.split(':', 1)[1]}.json").write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        arq_form[d["arquetipo"]] += 1
        arq_bloque.update(d["bloques"].values())
        for r in d["elementos"].values():
            estados[r["tipo"], r["estado"]] += 1
            if r["estado"] not in ("reconocido", "no_reconocido"):
                continue
            for clave in ("TOTAL", d["modulo"]):
                c = por_modulo[clave]["triggers" if r["tipo"] == "trigger" else "unidades"]
                c["total"] += 1
                c["lineas"] += r["lineas"]
                if r["estado"] == "reconocido":
                    c["reconocidos"] += 1
                    c[r["categoria"]] += 1
                    c["lineas_reconocidas"] += r["lineas"]
            if r["estado"] == "reconocido":
                uso[r["patron"]] += 1
            else:
                razones[r["razon"].split(":")[0]] += 1
    for m in por_modulo.values():
        for c in m.values():
            c["pct"] = _pct(c["reconocidos"], c["total"])
            c["pct_lineas"] = _pct(c["lineas_reconocidas"], c["lineas"])
    top = sorted(formas.items(), key=lambda kv: (-len(kv[1]["formularios"]) * kv[1]["lineas"], kv[0]))[:_TOP_FORMAS]
    resumen = {
        "formato_clasificacion": FORMATO,
        "patrones": {"total": len(patrones), "por_capa": dict(sorted(Counter(p.capa for p in patrones).items()))},
        "formularios": len(docs),
        "estados": {f"{t}/{e}": n for (t, e), n in sorted(estados.items())},
        "por_modulo": {k: por_modulo[k] for k in sorted(por_modulo, key=lambda k: (k != "TOTAL", k))},
        "razones_no_reconocido": dict(sorted(razones.items())),
        "uso_patrones": dict(sorted(uso.items(), key=lambda kv: (-kv[1], kv[0]))),
        "arquetipos_formulario": dict(sorted(arq_form.items())),
        "arquetipos_bloque": dict(sorted(arq_bloque.items())),
        "formas_no_reconocidas": [
            {"forma": k, "formularios": len(v["formularios"]), "elementos": v["elementos"], "lineas": v["lineas"],
             "nombres": dict(v["nombres"].most_common(3))}
            for k, v in top
        ],
    }
    (destino / "resumen.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (destino / "RESUMEN.md").write_text(_markdown(resumen), encoding="utf-8")
    return resumen


def _markdown(r: dict) -> str:
    t = r["por_modulo"].get("TOTAL", {"triggers": _vacio() | {"pct": 0, "pct_lineas": 0}, "unidades": _vacio() | {"pct": 0, "pct_lineas": 0}})
    lineas = [
        "# Clasificación por patrones",
        "",
        f"Generado por `legacy-extractor clasificar` (formato {r['formato_clasificacion']}). Catálogo: "
        f"{r['patrones']['total']} patrones verificados ({', '.join(f'{k} {v}' for k, v in r['patrones']['por_capa'].items())}). "
        f"Formularios: {r['formularios']}.",
        "",
        "Solo cuentan los triggers y unidades con código propio: el código heredado se clasifica en el módulo padre "
        "(estado `heredado`) y los triggers vacíos no cuentan. \"Delegación\" = el trigger solo llama rutinas: "
        "está reconocido, pero la lógica está en esas rutinas.",
        "",
        "| | Total | Reconocidos | % | Mecánico | Delegación | Líneas | % líneas |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for etiqueta, c in (("Triggers", t["triggers"]), ("Unidades de programa", t["unidades"])):
        lineas.append(f"| {etiqueta} | {c['total']} | {c['reconocidos']} | {c['pct']} | {c['mecanico']} | {c['delegacion']} "
                      f"| {c['lineas']} | {c['pct_lineas']} |")
    lineas += ["", "## Por módulo (triggers)", "", "| Módulo | Triggers | % reconocidos | Líneas | % líneas | Unidades | % unidades |",
               "|---|---:|---:|---:|---:|---:|---:|"]
    for m, c in r["por_modulo"].items():
        if m == "TOTAL":
            continue
        tr, un = c["triggers"], c["unidades"]
        lineas.append(f"| {m} | {tr['total']} | {tr['pct']} | {tr['lineas']} | {tr['pct_lineas']} | {un['total']} | {un['pct']} |")
    lineas += ["", "## Arquetipos", "", "| Arquetipo | Formularios | Bloques |", "|---|---:|---:|"]
    for a in sorted(set(r["arquetipos_formulario"]) | set(r["arquetipos_bloque"])):
        lineas.append(f"| {a} | {r['arquetipos_formulario'].get(a, 0)} | {r['arquetipos_bloque'].get(a, 0)} |")
    lineas += ["", "## Estados", "", "| Tipo/estado | Elementos |", "|---|---:|"]
    lineas += [f"| {k} | {v} |" for k, v in r["estados"].items()]
    lineas += ["", "## Razones de no reconocimiento", "", "| Razón | Elementos |", "|---|---:|"]
    lineas += [f"| {k} | {v} |" for k, v in r["razones_no_reconocido"].items()]
    lineas += ["", "## Uso de patrones", "", "| Patrón | Elementos |", "|---|---:|"]
    lineas += [f"| `{k}` | {v} |" for k, v in r["uso_patrones"].items()]
    lineas += ["", f"## Formas no reconocidas más frecuentes (formularios × líneas, {len(r['formas_no_reconocidas'])})", "",
               "Forma normalizada: `ID` = identificador, `:B` = ítem o variable, `'S'` = cadena, `N` = número. Candidatas a patrón nuevo.", "",
               "| # | Formularios | Elementos | Líneas | Nombres | Forma |", "|---:|---:|---:|---:|---|---|"]
    for n, fo in enumerate(r["formas_no_reconocidas"], 1):
        texto = fo["forma"] if len(fo["forma"]) <= 300 else fo["forma"][:300] + " …"
        nombres = ", ".join(fo["nombres"])
        lineas.append(f"| {n} | {fo['formularios']} | {fo['elementos']} | {fo['lineas']} | {nombres} | `{texto.replace('|', '¦')}` |")
    return "\n".join(lineas) + "\n"
