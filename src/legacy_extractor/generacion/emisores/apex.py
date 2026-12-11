"""Emisor APEX 26.2 (APEXlang): plan/<FORM>.json → páginas de la app del cliente + trazabilidad y tareas para la IA.

Diseño: docs/superpowers/specs/2026-12-10-generar-apex-y-skills-design.md (enfoque A).
- Se reescriben en cada ejecución: las páginas generadas (aplicacion/pages/, listadas en el manifiesto), las LOV
  compartidas sin binds, shared-components/lists/navigation-menu.apx y <destino>/<MÓDULO>/generado/.
- Se crean solo si no existen y nunca se tocan después: <MÓDULO>/sql/<mod>_<form>_manual_pkg.sql (los cuatro
  ganchos que llaman las páginas). Las páginas <base>+50..99 son manuales: `generar` no las crea ni las borra.
- Por pantalla: listado (Interactive Report) en <base>+2k y modal (región form, clave ROWID) en <base>+2k+1; un
  detalle (filtros de otro bloque) no tiene listado propio: va como Interactive Report en la modal del maestro.
- Lo que este destino no genera (lookups, LOV con binds o con varios retornos, criterios y parámetros de pantalla,
  pantallas filtradas por algo que no es un bloque generado) pasa a pendiente_ia; nunca se omite.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ...model import ADAPTADOR_DOCUMENTO, Formulario
from ...plsql.lexer import significativos
from ..comun import ErrorGenerar, avisos_manual, cargar_planes, conteo, copiar_paquetes, efectivo, filas_manual, seg, tareas, trazabilidad

PLANTILLAS = Path(__file__).resolve().parent.parent / "plantillas" / "apex"
FORMATO = "1"
NO_CUBRE = ("campo calculado por lookup", "parámetro de la pantalla", "parámetros de la pantalla")
# ponytail: 25 pantallas por módulo (bloques de 100 páginas, 50 generadas); un módulo mayor da ErrorGenerar.
#   Si hace falta, repartir el módulo en submódulos de modulos.yaml.
MAX_GENERADAS = 50


def _nombre(s: str) -> str:
    """Nombre de ítem APEX: P<pág>_<esto>."""
    return re.sub(r"[^A-Z0-9_]", "_", s.upper())


def _alias(*partes: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "-", "-".join(partes).upper()).strip("-")


def _txt(s) -> str:
    """Un valor de APEXlang va en una sola línea."""
    return " ".join(str(s).split())


_ACCIONES = {"nuevo": "CREATE_RECORD", "borrar": "DELETE_RECORD", "guardar": "COMMIT_FORM"}


def _accion_boton(codigo: str) -> str | None:
    """nuevo / borrar / guardar si el WHEN-BUTTON-PRESSED empieza llamando a ese built-in (DELETE_RECORD; COMMIT_FORM es
    borrar). Un botón que guarda como paso previo de otra cosa (BEGIN IF … COMMIT_FORM …) no cuenta."""
    toks = significativos(codigo)
    primero = toks[0].texto.upper() if toks else ""
    return next((a for a in ("borrar", "nuevo", "guardar") if _ACCIONES[a] == primero), None)


def _etiquetas_botones(f: Formulario) -> dict[str, dict[str, str]]:
    """bloque → {nuevo, borrar, guardar: texto}: el del botón del Forms con esa acción en el bloque; si no hay, el texto
    de los botones del formulario con esa acción si es uno solo; si no, el nombre del built-in (nunca uno inventado)."""
    por_bloque: dict[str, dict[str, str]] = {}
    del_form: dict[str, list[str]] = {a: [] for a in _ACCIONES}
    for b in f.bloques:
        propias = por_bloque.setdefault(b.nombre, {})
        for i in b.items:
            for t in i.triggers:
                if t.nombre.upper() == "WHEN-BUTTON-PRESSED" and t.codigo and i.etiqueta and (a := _accion_boton(t.codigo.texto)):
                    propias.setdefault(a, _txt(i.etiqueta))
                    del_form[a].append(_txt(i.etiqueta))
    return {b: {a: propias.get(a) or (del_form[a][0] if len(set(del_form[a])) == 1 else _ACCIONES[a]) for a in _ACCIONES}
            for b, propias in por_bloque.items()}


def _sql(s: str) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def _registro(destino: Path) -> dict:
    """<destino>/paginas_apex.json: número de página de cada módulo y pantalla, asignado una vez y nunca cambiado
    (las páginas manuales y el paquete manual usan esos números). Se versiona con el cliente; no borrar."""
    ruta = destino / "paginas_apex.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {"formato": FORMATO, "modulos": {}, "pantallas": {}}


def _numerar(reg: dict, salida: Path, modulo: str, todos: list[dict]) -> dict[tuple[str, str], int]:
    """Base del módulo (propuesta: 1000 + 100 × posición alfabética; si está tomada, la primera libre) y página de
    cada pantalla (la primera libre de <base>+0..48, de dos en dos). Lo ya asignado no se mueve."""
    if modulo not in reg["modulos"]:
        mods = sorted({json.loads(p.read_text(encoding="utf-8"))["modulo"] for p in (salida / "plan").glob("*.json")})
        usadas = set(reg["modulos"].values())
        base = 1000 + 100 * mods.index(modulo)
        while base in usadas:
            base += 100
        if base > 9800:
            raise ErrorGenerar(f"{modulo}: su página base {base} pasa de 9800 (sus páginas manuales llegarían a 9999 = "
                               f"login); hay {len(mods)} módulos en {salida / 'plan'}")
        reg["modulos"][modulo] = base
    base = reg["modulos"][modulo]
    tomadas = {v for k, v in reg["pantallas"].items() if k.split("/")[0] == modulo}
    res = {}
    for p in sorted(todos, key=lambda x: x["formulario"]):
        for pt in p["pantallas"]:
            clave = f"{modulo}/{p['formulario']}/{pt['bloque']}"
            if clave not in reg["pantallas"]:
                libre = next((base + k for k in range(0, MAX_GENERADAS, 2) if base + k not in tomadas), None)
                if libre is None:
                    raise ErrorGenerar(f"{modulo}: no quedan páginas libres en {base}..{base + MAX_GENERADAS - 1} "
                                       "(25 pantallas por módulo); repártalo en submódulos")
                reg["pantallas"][clave] = libre
                tomadas.add(libre)
            res[(p["formulario"], pt["bloque"])] = reg["pantallas"][clave]
    return res


def _primeros(p: dict) -> set[str]:
    """Ítems con columna que son el primero de su columna (un segundo ítem sobre la misma columna no se genera)."""
    vistos, res = set(), set()
    for c in p["campos"]:
        if c["columna"] and c["columna"] not in vistos:
            vistos.add(c["columna"])
            res.add(c["item"])
    return res


def _lov_ok(lv: dict, p: dict) -> str | None:
    """Columna de retorno si la LOV se genera en APEX: sin binds, puesta en un solo campo visible con columna (el
    primero de su columna), y con un único retorno a un campo con columna, que es ese mismo campo."""
    con_lov = [c for c in p["campos"] if (c["lov"] or "").upper() == lv["lov"].upper()]
    if lv["binds"] or len(con_lov) != 1:
        return None
    c = con_lov[0]
    if not (c["columna"] and c["visible"] and c["item"] in _primeros(p)):
        return None
    bd = {x["item"] for x in p["campos"] if x["columna"]}
    a_bd = [col for col, item in lv["retorno"].items() if item in bd]
    return a_bd[0] if len(a_bd) == 1 and lv["retorno"][a_bd[0]] == c["item"] else None


def _pantallas_ok(plan: dict) -> dict[str, dict]:
    """Pantallas que este destino genera: sin filtros, o filtradas solo por campos con columna de otra pantalla
    generada (detalle). Se repite hasta que no cambie (un detalle de un detalle)."""
    ok = {p["bloque"]: p for p in plan["pantallas"]}
    cambio = True
    while cambio:
        cambio = False
        for b, p in list(ok.items()):
            for x in p["filtros"]:
                m = x["item"].split(".")[0]
                campos = {c["item"] for c in ok[m]["campos"] if c["columna"]} if m in ok and m != b else set()
                if x["fuente"] != "bloque" or x["item"] not in campos:
                    del ok[b]
                    cambio = True
                    break
    return ok


def _plan_apex(plan: dict) -> tuple[dict, dict[str, dict]]:
    """Copia del plan con lo que este destino no genera pasado a pendiente_ia."""
    ok = _pantallas_ok(plan)
    lovs_ok = {lv["lov"] for p in ok.values() for lv in p["lovs"] if _lov_ok(lv, p)}
    grupos_ok = {lv["grupo"] for p in ok.values() for lv in p["lovs"] if lv["lov"] in lovs_ok}
    rel_detalle = {r["relacion"]: p["bloque"] for p in plan["pantallas"] for r in p["relaciones"]}
    bloques = {p["bloque"] for p in plan["pantallas"]}
    maestros_sin_detalle = {r["maestro"] for p in plan["pantallas"] if p["bloque"] not in ok for r in p["relaciones"]}
    duplicados = {c["item"] for p in ok.values() for c in p["campos"] if c["columna"] and c["item"] not in _primeros(p)}
    elementos = {}
    for id_, e in plan["elementos"].items():
        tipo, _, resto = id_.partition(":")
        blq = resto.split(".")[0]
        fuera = e["via"] == "generado" and (
            (e.get("patron") or "").startswith("lookup_descripcion")
            or any(e["destino"].startswith(x) for x in NO_CUBRE)
            or (tipo in ("BLOQUE", "ITEM", "TRIGGER") and blq in bloques and blq not in ok)
            or (tipo == "ITEM" and resto in duplicados)
            or ((e.get("patron") or "").startswith("relacion_") and blq in maestros_sin_detalle)
            or (tipo == "RELACION" and rel_detalle.get(resto) not in ok)
            or (tipo == "LOV" and resto not in lovs_ok)
            or (tipo == "GRUPO_REGISTROS" and resto not in grupos_ok))
        elementos[id_] = {"via": "pendiente_ia", "razon": f"sin generador en destino apex: {e['destino']}"} if fuera else e
    pend = [i for i, e in elementos.items() if e["via"] == "pendiente_ia"]
    return {**plan, "elementos": elementos, "pendientes_ia": pend}, ok


def _campos(p: dict, pag: int, lovs: dict[str, str]) -> list[dict]:
    res, vistos = [], set()
    for c in map(efectivo, p["campos"]):
        if not c["columna"] or c["columna"] in vistos:
            continue
        vistos.add(c["columna"])
        tipo_dato = (c["tipo_dato"] or "").lower()
        dt = "number" if tipo_dato == "number" else "date" if tipo_dato.startswith("date") else "varchar2"
        lov = lovs.get(c["lov"].upper()) if c["lov"] else None
        lista = " union all ".join(f"select {_sql(e['etiqueta'])} d, {_sql(e['valor'])} r from dual" for e in c["lista"])
        if not c["visible"]:
            tipo = "hidden"
        elif lov or lista:
            tipo = "selectList"
        else:
            tipo = {"number": "numberField", "date": "datePicker"}.get(dt, "textField")
        res.append({**c, "nombre": f"P{pag}_{_nombre(c['item'].split('.')[-1])}", "columna": c["columna"], "dt": dt,
                    "tipo": tipo, "lov": lov, "lista": lista, "etiqueta": _txt(c["etiqueta"]),
                    "max": c["longitud"] if tipo == "textField" and c["longitud"] else None})
    return res


def _select(p: dict, campos: list[dict], where: str | None) -> str:
    cols = ", ".join(["ROWIDTOCHAR(ROWID) AS LX_ROWID"] + [c["columna"] for c in campos])
    # SUPUESTO: sin ORDER BY en el bloque se ordena por la primera columna (la convención pide la clave; el plan no la trae).
    orden = p["order_by"] or (campos[0]["columna"] if campos else "1")
    return f"SELECT {cols} FROM {p['tabla']}" + (f" WHERE {where}" if where else "") + f" ORDER BY {orden}"


def _pares_filtro(where: str, filtros: list[dict]) -> list[tuple[str, str]]:
    """(columna del detalle, ítem del maestro) de cada `COLUMNA = :param` del WHERE: valores de un alta nueva."""
    item = {x["param"]: x["item"] for x in filtros}
    return [(col.upper(), item[par]) for col, par in re.findall(r"(\w+)\s*=\s*:(\w+)", where or "") if par in item]


def generar(salida: Path, objetivo: str, destino: Path) -> dict:
    app = destino / "aplicacion"
    if not (app / "application.apx").is_file():
        raise ErrorGenerar(f"No existe la app en {app}: créela desde apex/plantillas/aplicacion/ (skill migrar-apex)")
    modulo, planes = cargar_planes(salida, objetivo)
    _, todos = cargar_planes(salida, modulo)  # numeración estable aunque se genere un solo formulario
    reg = _registro(destino)
    paginas = _numerar(reg, salida, modulo, todos)
    base = reg["modulos"][modulo]
    mod = seg(modulo).replace("-", "_")
    env = Environment(loader=FileSystemLoader(PLANTILLAS), undefined=StrictUndefined, keep_trailing_newline=True,
                      autoescape=False, trim_blocks=True, lstrip_blocks=True)

    carpeta_mod = destino / modulo / "generado"
    previo = json.loads((carpeta_mod / "manifiesto_generado.json").read_text(encoding="utf-8")) \
        if (carpeta_mod / "manifiesto_generado.json").is_file() else {"formularios": []}
    solo_uno = len(planes) == 1 and planes[0]["formulario"] == objetivo.upper()
    otros = [x for x in previo["formularios"] if x["formulario"] not in {p["formulario"] for p in planes}] if solo_uno else []
    for x in previo["formularios"]:
        if x not in otros:
            for a in x["archivos"]:
                (app / a).unlink(missing_ok=True)
    carpeta_mod.mkdir(parents=True, exist_ok=True)

    formularios, tareas_ia, creados_manual, por_padre, avisos = list(otros), [], [], {}, []
    for plan_orig in planes:
        plan, ok = _plan_apex(plan_orig)
        form = plan["formulario"]
        pkg = f"{mod}_{seg(form).replace('-', '_')}_manual_pkg"
        archivos: dict[str, str] = {}
        lovs: dict[str, str] = {}
        for p in ok.values():
            for lv in p["lovs"]:
                ret = _lov_ok(lv, p)
                if ret and lv["lov"].upper() not in lovs:
                    nombre = seg(f"{modulo}-{form}-{lv['lov']}")
                    lovs[lv["lov"].upper()] = nombre
                    otras = [c for c in lv["columnas"] if c != ret]
                    archivos[f"shared-components/lovs/{nombre}.apx"] = env.get_template("lov.apx.j2").render(
                        nombre=nombre, lov=lv, retorno=ret, display=otras[0] if otras else ret, form=form)
        modal_de = {b: paginas[(form, b)] + 1 for b in ok}
        detalles = {b: [d for d, pd in ok.items() if pd["filtros"] and pd["filtros"][0]["item"].split(".")[0] == b]
                    for b in ok}
        campos = {b: _campos(p, modal_de[b], lovs) for b, p in ok.items()}
        item_modal = {}
        for b, p in ok.items():
            por_col = {c["columna"]: c["nombre"] for c in campos[b]}
            item_modal.update({c["item"]: por_col[c["columna"]] for c in p["campos"] if c["columna"] in por_col})
        f_etiquetas = _etiquetas_botones(ADAPTADOR_DOCUMENTO.validate_json(
            (salida / "modelo/formulario" / f"{form}.json").read_text(encoding="utf-8")).artefacto)
        menu = None
        for b, p in ok.items():
            pag = paginas[(form, b)]
            es_detalle = bool(p["filtros"])
            comun = {"form": form, "titulo": _txt(plan["titulo"]), "p": p, "bloque": b, "region": seg(b),
                     "campos": campos[b], "modal": modal_de[b], "pkg": pkg, "base": base,
                     "mod_form": _alias(modulo, form), "ops": p["operaciones"],
                     "botones": f_etiquetas.get(b, dict(_ACCIONES))}
            regiones = []
            for d in detalles[b]:
                pd = ok[d]
                where = pd["where"]
                for x in pd["filtros"]:
                    where = re.sub(rf":{x['param']}\b", ":" + item_modal[x["item"]], where)
                regiones.append({"bloque": d, "region": seg(d), "sql": _select(pd, campos[d], where), "campos": campos[d],
                                 "modal": modal_de[d], "ops": pd["operaciones"],
                                 "botones": f_etiquetas.get(d, dict(_ACCIONES)), "map_id": f"{modal_de[b]}2{len(regiones)}",
                                 "alta": [(f"P{modal_de[d]}_{_nombre(col)}", item_modal[it])
                                          for col, it in _pares_filtro(pd["where"], pd["filtros"])
                                          if any(c["columna"] == col for c in campos[d])]})
            if not es_detalle:
                alias = _alias(modulo, form, b)
                archivos[f"pages/p{pag:05d}-{alias.lower()}.apx"] = env.get_template("listado.apx.j2").render(
                    **comun, pagina=pag, alias=alias, sql=_select(p, campos[b], p["where"]))
                menu = menu or pag
            alias = _alias(modulo, form, b, "REGISTRO")
            archivos[f"pages/p{modal_de[b]:05d}-{alias.lower()}.apx"] = env.get_template("modal.apx.j2").render(
                **comun, pagina=modal_de[b], alias=alias, detalles=regiones)
        for rel, texto in sorted(archivos.items()):
            (app / rel).parent.mkdir(parents=True, exist_ok=True)
            (app / rel).write_text(texto, encoding="utf-8")
        rel_pkg = f"{modulo}/sql/{pkg}.sql"
        if not (destino / rel_pkg).exists():
            (destino / rel_pkg).parent.mkdir(parents=True, exist_ok=True)
            (destino / rel_pkg).write_text(env.get_template("manual_pkg.sql.j2").render(pkg=pkg, form=form, modulo=modulo),
                                           encoding="utf-8")
            creados_manual.append(rel_pkg)
        f_modelo = ADAPTADOR_DOCUMENTO.validate_json(
            (salida / "modelo/formulario" / f"{form}.json").read_text(encoding="utf-8")).artefacto
        resueltas = filas_manual(destino / modulo / f"TRAZABILIDAD_{form}.md")
        avisos += avisos_manual(plan_orig, resueltas, modulo)
        principal = next((a for a in sorted(archivos) if a.startswith("pages/")), rel_pkg)
        pagina_de = {b: next(a for a in archivos if a.startswith(f"pages/p{modal_de[b]:05d}-")) for b in ok}
        lov_de = {lv["lov"].upper(): f"shared-components/lovs/{lovs[lv['lov'].upper()]}.apx"
                  for p in ok.values() for lv in p["lovs"] if lv["lov"].upper() in lovs}
        lov_de.update({lv["grupo"].upper(): lov_de[lv["lov"].upper()]
                       for p in ok.values() for lv in p["lovs"] if lv["lov"].upper() in lov_de})

        def ruta(id_: str) -> str:
            resto = id_.partition(":")[2]
            return lov_de.get(resto) or pagina_de.get(resto.split(".")[0]) or principal
        (carpeta_mod / f"TRAZABILIDAD_{form}.md").write_text(trazabilidad(
            plan, modulo, "apex", "APEX 26.2", resueltas, ruta, rel_pkg,
            "Rutas de páginas relativas a `aplicacion/`."), encoding="utf-8")
        formularios.append({
            "formulario": form, "nombre": form, "titulo": _txt(plan["titulo"]), "pagina_menu": menu,
            "archivos": sorted(archivos), "paquete_manual": rel_pkg, **conteo(plan, resueltas),
            "patrones": dict(sorted(Counter(e["patron"] for e in plan["elementos"].values() if e.get("patron")).items())),
        })
    formularios.sort(key=lambda x: x["formulario"])
    # Las tareas salen siempre de todos los formularios del módulo: el código heredado del mismo padre va una sola vez
    # (con `tambien_en`) aunque se genere un solo formulario.
    for pl in todos:
        form = pl["formulario"]
        f_modelo = ADAPTADOR_DOCUMENTO.validate_json(
            (salida / "modelo/formulario" / f"{form}.json").read_text(encoding="utf-8")).artefacto
        tareas_ia += tareas(_plan_apex(pl)[0], f_modelo, por_padre, filas_manual(destino / modulo / f"TRAZABILIDAD_{form}.md"),
                            {"sql": f"{modulo}/sql/{mod}_{seg(form).replace('-', '_')}_manual_pkg.sql"})
    (destino / "paginas_apex.json").write_text(json.dumps(reg, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                                                encoding="utf-8")
    (carpeta_mod / "TAREAS_IA.json").write_text(json.dumps(
        {"formato_tareas": FORMATO, "modulo": modulo, "destino": "apex", "tareas": tareas_ia},
        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifiesto = {"formato_manifiesto_generado": FORMATO, "modulo": modulo, "destino": "apex", "formularios": formularios}
    if paquetes_bd := copiar_paquetes(salida, cargar_planes(salida, modulo)[1], destino / modulo / "sql"):
        manifiesto["paquetes_bd"] = paquetes_bd
    (carpeta_mod / "manifiesto_generado.json").write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False) + "\n",
                                                           encoding="utf-8")
    _menu(app, destino, env)
    return {**manifiesto, "avisos": avisos, "manual_creados": creados_manual, "tareas": len(tareas_ia)}


def _menu(app: Path, destino: Path, env: Environment) -> None:
    """navigation-menu.apx: Home + un formulario generado por entrada (de todos los módulos), en orden de página."""
    forms = []
    for m in sorted(destino.glob("*/generado/manifiesto_generado.json")):
        d = json.loads(m.read_text(encoding="utf-8"))
        if d.get("destino") == "apex":
            forms += [x for x in d["formularios"] if x["pagina_menu"]]
    forms.sort(key=lambda x: x["pagina_menu"])
    (app / "shared-components/lists").mkdir(parents=True, exist_ok=True)
    (app / "shared-components/lists/navigation-menu.apx").write_text(
        env.get_template("navigation-menu.apx.j2").render(forms=[{**x, "id": seg(x["formulario"])} for x in forms]),
        encoding="utf-8")
