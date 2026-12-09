"""Emisor React + NestJS: plan/<FORM>.json → código en la app del cliente + trazabilidad y tareas para la IA.

Separación generado / manual (diseño §4.3):
- se reescriben enteros en cada ejecución: api/src/<mod>/generado/, web/src/features/<mod>/generado/,
  web/src/routes/_app/<mod>/<form>.tsx, web/src/generado/ (componente común), api/src/generado.module.ts,
  web/src/components/layout/data/generado.ts y <destino>/<MÓDULO>/generado/ (TRAZABILIDAD_<FORM>.md,
  TAREAS_IA.json, manifiesto_generado.json);
- se crean solo si no existen y nunca se tocan después: api/src/<mod>/manual/<form>/reglas.ts y
  web/src/features/<mod>/manual/<form>/reglas.ts (puntos de extensión);
- main.ts y sidebar-data.ts reciben una sola vez el enganche al código generado.

Forma copiada de react/referencia y del piloto CATEGORIES_FORM: listado paginado + modal, SQL sin calificar,
conexión como el usuario de la sesión, errores ORA por el filtro global, `// Origen:` en cada fragmento.
Sin paquetes PL/SQL (paso 12e).
"""

from __future__ import annotations

import json
import re
import shutil
from collections import Counter
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ...model import ADAPTADOR_DOCUMENTO, Formulario
from ...plsql.lexer import significativos
from ..plan import _clave, _familia

PLANTILLAS = Path(__file__).resolve().parent.parent / "plantillas" / "react"
COMUNES_WEB = ("tipos.ts", "logica.ts", "logica.test.ts", "pantalla-generada.tsx")
FORMATO = "1"


class ErrorGenerar(Exception):
    pass


def _seg(nombre: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")


def _ident(nombre: str) -> str:
    return re.sub(r"\W", "_", nombre)


def _clase(nombre: str) -> str:
    return "".join(p.capitalize() for p in re.split(r"[^A-Za-z0-9]+", nombre) if p) or "Formulario"


def _es_fecha(c: dict) -> bool:
    return (c["tipo_dato"] or "").lower().startswith("date")


def _es_numero(c: dict) -> bool:
    return (c["tipo_dato"] or "").lower() == "number"


def _efectivo(c: dict) -> dict:
    """Tipo de la columna de la BD si hay instantánea; si no, el del .fmb (SUPUESTO). Longitud: la menor de las dos
    (Forms no deja escribir más que el ítem y la BD no guarda más que la columna)."""
    if not c.get("bd"):
        return c
    fam = {"numero": "Number", "fecha": "Date", "texto": "Char"}.get(_familia(c["bd"]["tipo_dato"]) or "", c["tipo_dato"])
    largos = [x for x in (c["bd"]["longitud"], c["longitud"]) if x]
    return {**c, "tipo_dato": fam, "longitud": min(largos) if fam == "Char" and largos else None}


def _decoradores(c: dict) -> tuple[str, str]:
    d = ["@ApiProperty()" if c["obligatorio"] else "@ApiPropertyOptional()"]
    if not c["obligatorio"]:
        d.append("@IsOptional()")
    if _es_numero(c):
        d.append("@IsNumber()")
        tipo = "number"
    elif _es_fecha(c):
        d.append("@IsDateString()")
        tipo = "string"
    else:
        d.append("@IsString()")
        if c["obligatorio"]:
            d.append("@IsNotEmpty()")
        if c["longitud"]:
            d.append(f"@MaxLength({c['longitud']})")
        tipo = "string"
    return " ".join(d), tipo


def _bloque_api(p: dict, f: dict) -> dict:
    bd = []
    vistas = set()
    for c in p["campos"]:
        if c["columna"] and c["columna"] not in vistas:
            vistas.add(c["columna"])
            c = _efectivo(c)
            deco, tipo_ts = _decoradores(c)
            bd.append({**c, "decoradores": deco, "tipo_ts": tipo_ts, "fecha": _es_fecha(c)})
    t = p["tabla"]
    sel = ", ".join(['ROWIDTOCHAR(ROWID) AS "rowid_"'] + [f'{c["columna"]} AS "{c["clave"]}"' for c in bd])
    sql = f"SELECT {sel} FROM {t}" + (f" WHERE {p['where']}" if p["where"] else "") + \
          (f" ORDER BY {p['order_by']}" if p["order_by"] else "")
    binds = "{ " + ", ".join(f"v_{c['clave']}: " + (f"fecha(d.{c['clave']})" if c["fecha"] else f"d.{c['clave']} ?? null")
                             for c in bd) + " }"
    lookups = []
    for lk in p["lookups"]:
        entradas = [{"param": k, "expr": (f"(fila.{v['campo']} ?? null) as never" if "campo" in v
                                          else f"valor(q.{v['filtro']})")} for k, v in sorted(lk["entradas"].items())]
        salidas = [{"param": k, "clave": v} for k, v in sorted(lk["salidas"].items())]
        lookups.append({**lk, "codigo": f"BEGIN\n{lk['codigo'].strip()}\nEND;", "entradas": entradas, "salidas": salidas})
    return {
        "bloque": p["bloque"], "ident": _ident(p["bloque"]), "seg": _seg(p["bloque"]), "dto": f"Reg{_ident(p['bloque'])}",
        "tabla": t, "arquetipo": p["arquetipo"], "relaciones": p["relaciones"],
        "ops": {k: p["operaciones"][k] and bool(bd) for k in ("insertar", "actualizar", "borrar")},
        "filtros": [x["param"] for x in p["filtros"]], "sql_select": sql, "campos_bd": bd,
        "claves_bd": [f"v_{c['clave']}" for c in bd], "binds_registro": binds, "lookups": lookups,
        "insert_sql": f"INSERT INTO {t} ({', '.join(c['columna'] for c in bd)}) VALUES "
                      f"({', '.join(':v_' + c['clave'] for c in bd)})",
        "update_sql": f"UPDATE {t} SET {', '.join(c['columna'] + ' = :v_' + c['clave'] for c in bd)} "
                      "WHERE ROWID = CHARTOROWID(:rowid_)",
        "delete_sql": f"DELETE FROM {t} WHERE ROWID = CHARTOROWID(:rowid_)",
    }


def _definicion_web(plan: dict, f: dict, bloques_api: list[dict]) -> dict:
    claves = {c["item"]: (p["bloque"], c["clave"]) for p in plan["pantallas"] for c in p["campos"]}
    claves.update({x["item"]: (x["item"].split(".")[0], x["clave"]) for x in plan["parametros_pantalla"]})
    bloques = []
    for p, b in zip(plan["pantallas"], bloques_api):
        lovs = {}
        for lv in p["lovs"]:
            retorno = {col: claves[item][1] for col, item in lv["retorno"].items()
                       if item in claves and claves[item][0] == p["bloque"]}
            lovs[lv["lov"]] = {"ruta": f"{f['ruta_api']}/lov/{_seg(lv['lov'])}", "retorno": retorno}
        bloques.append({
            "bloque": p["bloque"],
            "ruta": f"{f['ruta_api']}/{b['seg']}",
            "operaciones": b["ops"],
            "filtros": [{"param": x["param"], "fuente": x["fuente"], "bloque": x["item"].split(".")[0],
                         "clave": claves.get(x["item"], ("", _clave(x["item"].split(".")[-1])))[1]}
                        for x in p["filtros"]],
            "campos": [{
                "clave": c["clave"], "item": c["item"], "etiqueta": c["etiqueta"], "tipoDato": c["tipo_dato"],
                "longitud": c["longitud"], "obligatorio": c["obligatorio"], "visible": c["visible"],
                "soloLectura": c["solo_lectura"], "bd": bool(c["columna"]), "lista": c["lista"],
                "lov": c["lov"].upper() if c["lov"] and c["lov"].upper() in lovs else None,
                "copiaDe": ({"bloque": claves[c["copia_valor_de"].upper()][0], "clave": claves[c["copia_valor_de"].upper()][1]}
                            if c["copia_valor_de"] and c["copia_valor_de"].upper() in claves else None),
            } for c in map(_efectivo, p["campos"])],
            "lovs": lovs,
        })
    return {
        "formulario": plan["formulario"], "titulo": plan["titulo"],
        "parametros": [{"param": x["param"], "etiqueta": x["etiqueta"], "tipoDato": x["tipo_dato"], "longitud": x["longitud"]}
                       for x in plan["parametros_pantalla"]],
        "bloques": bloques,
    }


def _tablas(codigo: str) -> list[str]:
    toks = [t for t in significativos(codigo)]
    tablas, k = [], 0
    while k < len(toks):
        u = toks[k].texto.upper()
        if u in ("FROM", "JOIN", "UPDATE") or (u == "INTO" and k and toks[k - 1].texto.upper() == "INSERT"):
            k += 1
            while k < len(toks) and toks[k].tipo in ("ident", "qident"):
                nombre = toks[k].texto
                while k + 2 < len(toks) and toks[k + 1].texto == "." and toks[k + 2].tipo in ("ident", "qident"):
                    nombre += "." + toks[k + 2].texto
                    k += 2
                tablas.append(nombre.upper())
                k += 1
                if k < len(toks) and toks[k].tipo == "ident" and toks[k].texto.upper() not in ("WHERE", "SET", "ORDER", "GROUP", "VALUES"):
                    k += 1  # alias
                if k < len(toks) and toks[k].texto == ",":
                    k += 1
                    continue
                break
        else:
            k += 1
    return sorted(set(tablas) - {"DUAL"})


def _elemento_modelo(f: Formulario, id_: str):
    from ..plan import _triggers

    tipo, _, resto = id_.partition(":")
    if tipo == "UNIDAD":
        return next((u for u in f.unidades_programa if u.nombre.upper() == resto), None)
    if tipo == "TRIGGER":
        listas = [f.triggers] + [b.triggers for b in f.bloques] + [i.triggers for b in f.bloques for i in b.items]
        for ts in listas:
            for i, t in zip(_triggers(ts), ts):
                if i.upper() == id_:
                    return t
    return None


def _tareas(plan: dict, f: Formulario, mod: str, dir_: str, por_padre: dict) -> list[dict]:
    """Un paquete por pendiente; el código heredado del mismo objeto padre va una sola vez en el módulo."""
    tareas = []
    for id_ in plan["pendientes_ia"]:
        e = plan["elementos"][id_]
        el = _elemento_modelo(f, id_)
        tarea = {"id": id_, "formulario": plan["formulario"], "razon": e["razon"]}
        if el is not None and el.codigo is not None:
            h = getattr(el, "hereda_de", None)
            heredado = f"{h.modulo}.{h.objeto}" if h is not None and h.origen_codigo is not None else None
            if heredado and heredado in por_padre:
                por_padre[heredado]["tambien_en"].append(f"{plan['formulario']}#{id_}")
                continue
            tarea.update({
                "nombre": el.nombre,
                "ambito": getattr(el, "ambito", None),
                "heredado_de": heredado,
                "lineas": el.codigo.lineas,
                "codigo": el.codigo.texto,
                "items": sorted({hz.simbolo.upper().lstrip(":") for hz in el.codigo.hallazgos if hz.categoria == "referencia_item"}),
                "tablas": _tablas(el.codigo.texto),
                "rutinas": sorted({hz.simbolo.upper() for hz in el.codigo.hallazgos if hz.categoria == "llamada"}),
                "builtins": sorted({hz.simbolo.upper() for hz in el.codigo.hallazgos
                                    if hz.categoria not in ("referencia_item", "llamada", "variable_global", "variable_system")}),
                "tambien_en": [],
            })
            if heredado:
                por_padre[heredado] = tarea
        tarea["destino"] = {"api": f"api/src/{mod}/manual/{dir_}/reglas.ts",
                            "web": f"web/src/features/{mod}/manual/{dir_}/reglas.ts"}
        tareas.append(tarea)
    return tareas


def _md(s: str) -> str:
    return " ".join(str(s).split()).replace("|", "¦")


def _trazabilidad(plan: dict, f: dict, mod_nombre: str) -> str:
    api = f"api/src/{f['mod']}/generado/{f['dir']}/{f['dir']}.service.ts"
    web = f"web/src/features/{f['mod']}/generado/{f['dir']}/definicion.ts"
    man = f"api/src/{f['mod']}/manual/{f['dir']}/reglas.ts"
    filas = [
        f"# Trazabilidad Forms → React + NestJS — módulo {mod_nombre}, formulario {plan['formulario']}",
        "",
        "Prellenada por `legacy-extractor generar --destino react` (se reescribe en cada ejecución; las decisiones a mano",
        "van en el TRAZABILIDAD.md del módulo). Rutas relativas a `aplicacion/`. Estado: `generado (<patrón>)`,",
        "`pendiente-ia` (tarea en `TAREAS_IA.json`) o `pendiente-humano`. Sombra: pendiente hasta tener la BD del cliente.",
        "",
        "| Id | Elemento | Destino | Sombra | Estado |",
        "|---|---|---|---|---|",
    ]
    for id_, e in plan["elementos"].items():
        tipo = id_.split(":")[0]
        if e["via"] == "generado":
            destino = f"{e['destino']} (`{api if tipo in ('BLOQUE', 'TRIGGER', 'UNIDAD', 'RELACION', 'LOV', 'GRUPO_REGISTROS') else web}`)"
            estado = f"generado ({e.get('patron') or 'estructura'})"
        elif e["via"] == "pendiente_ia":
            destino, estado = f"`{man}` (TAREAS_IA.json): {e['razon']}", "pendiente-ia"
        else:
            destino, estado = e["razon"], "pendiente-humano"
        filas.append(f"| `{id_}` | {tipo.lower()} | {_md(destino)} | pendiente (sin BD del cliente) | {_md(estado)} |")
    return "\n".join(filas) + "\n"


def _enganchar(app: Path) -> list[str]:
    """Enganche único de main.ts y sidebar-data.ts al código generado. Devuelve avisos si no se pudo."""
    avisos = []
    main = app / "api/src/main.ts"
    s = main.read_text(encoding="utf-8")
    if "GeneradoModule" not in s:
        nuevo = s.replace("import { OracleErrorFilter } from './oracle-error.filter';",
                          "import { GeneradoModule } from './generado.module';\nimport { OracleErrorFilter } from './oracle-error.filter';", 1)
        nuevo = nuevo.replace("imports: [AuthModule]", "imports: [AuthModule, GeneradoModule]", 1)
        if nuevo.count("GeneradoModule") == 2:
            main.write_text(nuevo, encoding="utf-8")
        else:
            avisos.append(f"{main}: agregue GeneradoModule (./generado.module) a imports del AppModule")
    menu = app / "web/src/components/layout/data/sidebar-data.ts"
    s = menu.read_text(encoding="utf-8")
    if "menuGenerado" not in s:
        nuevo = s.replace("import { type SidebarData } from '../types'",
                          "import { type SidebarData } from '../types'\nimport { menuGenerado } from './generado'", 1)
        nuevo = nuevo.replace("navGroups: [],", "navGroups: [{ items: menuGenerado }],", 1)
        if nuevo.count("menuGenerado") == 2:
            menu.write_text(nuevo, encoding="utf-8")
        else:
            avisos.append(f"{menu}: agregue `menuGenerado` (./generado) a navGroups")
    return avisos


def _indices(app: Path, destino: Path) -> None:
    """generado.module.ts y el menú generado, con todos los formularios generados del cliente."""
    forms = []
    for m in sorted(destino.glob("*/generado/manifiesto_generado.json")):
        forms += json.loads(m.read_text(encoding="utf-8"))["formularios"]
    forms.sort(key=lambda x: (x["mod"], x["dir"]))
    imp = [f"import {{ {x['clase']}Controller }} from './{x['mod']}/generado/{x['dir']}/{x['dir']}.controller';\n"
           f"import {{ {x['clase']}Service }} from './{x['mod']}/generado/{x['dir']}/{x['dir']}.service';" for x in forms]
    (app / "api/src/generado.module.ts").write_text(
        "// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.\n"
        "import { Module } from '@nestjs/common';\n" + "".join(i + "\n" for i in imp) + "\n"
        "@Module({\n"
        f"  controllers: [{', '.join(x['clase'] + 'Controller' for x in forms)}],\n"
        f"  providers: [{', '.join(x['clase'] + 'Service' for x in forms)}],\n"
        "})\nexport class GeneradoModule {}\n", encoding="utf-8")
    items = "".join(f"  // Origen: FORMULARIO:{x['formulario']} (título de la ventana)\n"
                    f"  {{ title: {json.dumps(x['titulo'], ensure_ascii=False)}, url: '/{x['mod']}/{x['dir']}' }},\n" for x in forms)
    (app / "web/src/components/layout/data/generado.ts").write_text(
        "// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.\n"
        "// SUPUESTO: las opciones salen de los formularios generados con el título de su ventana, no de un menú de\n"
        "// Forms (los .mmb del cliente son barras de herramientas). Revisar contra el menú real (PENDIENTES.md).\n"
        "import { type NavItem } from '../types'\n\n"
        f"export const menuGenerado: NavItem[] = [\n{items}]\n", encoding="utf-8")


def generar(salida: Path, objetivo: str, destino: Path) -> dict:
    app = destino / "aplicacion"
    if not (app / "api/src/main.ts").is_file() or not (app / "web/src/main.tsx").is_file():
        raise ErrorGenerar(f"No existe la app en {app}: créela desde react/plantillas/aplicacion/ (skill migrar-react, paso 3)")
    planes = []
    for ruta in sorted((salida / "plan").glob("*.json")):
        p = json.loads(ruta.read_text(encoding="utf-8"))
        if objetivo.upper() in (p["modulo"].upper(), p["formulario"].upper()):
            planes.append(p)
    if not planes:
        raise ErrorGenerar(f"Ningún plan de {salida / 'plan'} es del módulo o formulario {objetivo} (¿ejecutó `planificar`?)")
    modulos = {p["modulo"] for p in planes}
    if len(modulos) > 1:
        raise ErrorGenerar(f"{objetivo}: planes de varios módulos ({', '.join(sorted(modulos))})")
    modulo = modulos.pop()
    mod = _seg(modulo)
    env = Environment(loader=FileSystemLoader(PLANTILLAS), undefined=StrictUndefined, keep_trailing_newline=True,
                      autoescape=False)
    carpeta_mod = destino / modulo / "generado"
    # Se borra lo generado antes del módulo (de un formulario, solo lo suyo si se generó el módulo entero antes).
    previo = json.loads((carpeta_mod / "manifiesto_generado.json").read_text(encoding="utf-8")) \
        if (carpeta_mod / "manifiesto_generado.json").is_file() else {"formularios": []}
    otros = [x for x in previo["formularios"] if x["formulario"] not in {p["formulario"] for p in planes}] \
        if len(planes) == 1 and planes[0]["formulario"] == objetivo.upper() else []
    for x in previo["formularios"]:
        if x in otros:
            continue
        for a in x["archivos"]:
            (app / a).unlink(missing_ok=True)
        for d in (app / f"api/src/{mod}/generado/{x['dir']}", app / f"web/src/features/{mod}/generado/{x['dir']}"):
            shutil.rmtree(d, ignore_errors=True)
    carpeta_mod.mkdir(parents=True, exist_ok=True)
    for n in COMUNES_WEB:
        (app / "web/src/generado").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PLANTILLAS / n, app / "web/src/generado" / n)

    formularios, tareas, creados_manual, por_padre = list(otros), [], [], {}
    for plan in planes:
        dir_ = _seg(plan["formulario"])
        f = {"nombre": plan["formulario"], "titulo": plan["titulo"], "modulo": modulo, "mod": mod, "dir": dir_,
             "clase": _clase(plan["formulario"]), "ruta_api": f"/api/{mod}/{dir_}"}
        bloques = [_bloque_api(p, f) for p in plan["pantallas"]]
        lovs = {}
        for p in plan["pantallas"]:
            for lv in p["lovs"]:
                lovs.setdefault(lv["lov"], {**lv, "ident": _ident(lv["lov"]), "seg": _seg(lv["lov"])})
        ctx = {"f": f, "bloques": bloques, "lovs": list(lovs.values())}
        definicion = _definicion_web(plan, f, bloques)
        archivos = {
            f"api/src/{mod}/generado/{dir_}/{dir_}.service.ts": env.get_template("servicio.ts.j2").render(ctx),
            f"api/src/{mod}/generado/{dir_}/{dir_}.controller.ts": env.get_template("controlador.ts.j2").render(ctx),
            f"api/src/{mod}/generado/{dir_}/dto.ts": env.get_template("dto.ts.j2").render(ctx),
            f"api/src/{mod}/generado/{dir_}/{dir_}.spec.ts": env.get_template("prueba.spec.ts.j2").render(ctx),
            f"web/src/features/{mod}/generado/{dir_}/definicion.ts": env.get_template("definicion.ts.j2").render(
                {**ctx, "definicion": json.dumps(definicion, indent=2, ensure_ascii=False)}),
            f"web/src/features/{mod}/generado/{dir_}/{dir_}.tsx": env.get_template("pantalla.tsx.j2").render(ctx),
            f"web/src/features/{mod}/generado/{dir_}/definicion.test.ts": env.get_template("definicion.test.ts.j2").render(
                {**ctx, "rutas": [b["ruta"] for b in definicion["bloques"]],
                 "bloques": [{"bloque": b["bloque"], "obligatorios": [c["clave"] for c in b["campos"] if c["bd"] and c["obligatorio"]]}
                             for b in definicion["bloques"]]}),
            f"web/src/routes/_app/{mod}/{dir_}.tsx": env.get_template("ruta.tsx.j2").render(ctx),
        }
        for rel, texto in archivos.items():
            (app / rel).parent.mkdir(parents=True, exist_ok=True)
            (app / rel).write_text(texto, encoding="utf-8")
        manual = {
            f"api/src/{mod}/manual/{dir_}/reglas.ts":
                f"// Puntos de extensión de {plan['formulario']} en la API. `generar` crea este archivo una vez y NUNCA lo\n"
                f"// sobrescribe: aquí va lo que resuelve la IA o una persona (tareas en {modulo}/generado/TAREAS_IA.json).\n"
                f"// Cada regla lleva `// Origen: <id>`.\n"
                f"import type {{ Reglas }} from '../../generado/{dir_}/{dir_}.service';\n\n"
                "export const reglas: Reglas = {};\n",
            f"web/src/features/{mod}/manual/{dir_}/reglas.ts":
                f"// Puntos de extensión de {plan['formulario']} en la web. `generar` crea este archivo una vez y NUNCA lo\n"
                "// sobrescribe. Cada regla lleva `// Origen: <id>`.\n"
                "import type { ReglasWeb } from '@/generado/tipos'\n\n"
                "export const reglas: ReglasWeb = {}\n",
        }
        for rel, texto in manual.items():
            if not (app / rel).exists():
                (app / rel).parent.mkdir(parents=True, exist_ok=True)
                (app / rel).write_text(texto, encoding="utf-8")
                creados_manual.append(rel)
        f_modelo = ADAPTADOR_DOCUMENTO.validate_json(
            (salida / "modelo/formulario" / f"{plan['formulario']}.json").read_text(encoding="utf-8")).artefacto
        tareas += _tareas(plan, f_modelo, mod, dir_, por_padre)
        (carpeta_mod / f"TRAZABILIDAD_{plan['formulario']}.md").write_text(_trazabilidad(plan, f, modulo), encoding="utf-8")
        cuenta = Counter(e["via"] for e in plan["elementos"].values())
        total = sum(cuenta.values())
        formularios.append({
            **{k: f[k] for k in ("nombre", "titulo", "mod", "dir", "clase")}, "formulario": plan["formulario"],
            "ruta_web": f"/{mod}/{dir_}", "ruta_api": f["ruta_api"], "archivos": sorted(archivos),
            "elementos": {"total": total, **{k: cuenta.get(k, 0) for k in ("generado", "pendiente_ia", "pendiente_humano")}},
            "pct_generado": round(100 * cuenta.get("generado", 0) / total, 1) if total else 0.0,
            "patrones": dict(sorted(Counter(e["patron"] for e in plan["elementos"].values() if e.get("patron")).items())),
        })
    formularios.sort(key=lambda x: x["formulario"])
    tareas_previas = [t for t in json.loads((carpeta_mod / "TAREAS_IA.json").read_text(encoding="utf-8"))["tareas"]
                      if t["formulario"] in {x["formulario"] for x in otros}] if otros and (carpeta_mod / "TAREAS_IA.json").is_file() else []
    (carpeta_mod / "TAREAS_IA.json").write_text(json.dumps(
        {"formato_tareas": FORMATO, "modulo": modulo, "destino": "react", "tareas": tareas_previas + tareas},
        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifiesto = {"formato_manifiesto_generado": FORMATO, "modulo": modulo, "destino": "react", "formularios": formularios}
    (carpeta_mod / "manifiesto_generado.json").write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _indices(app, destino)
    return {**manifiesto, "avisos": _enganchar(app), "manual_creados": creados_manual, "tareas": len(tareas_previas) + len(tareas)}
