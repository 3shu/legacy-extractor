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
from ..comun import (ErrorGenerar, avisos_manual, cargar_planes, conteo, copiar_paquetes, efectivo as _efectivo, filas_manual as _filas_manual,
                     ident as _ident, md as _md, seg as _seg, tareas, trazabilidad)
from ..plan import _clave, visible

PLANTILLAS = Path(__file__).resolve().parent.parent / "plantillas" / "react"
COMUNES_WEB = ("tipos.ts", "logica.ts", "logica.test.ts", "pantalla-generada.tsx")
FORMATO = "1"


def _clase(nombre: str) -> str:
    return "".join(p.capitalize() for p in re.split(r"[^A-Za-z0-9]+", nombre) if p) or "Formulario"


def _es_fecha(c: dict) -> bool:
    return (c["tipo_dato"] or "").lower().startswith("date")


def _es_numero(c: dict) -> bool:
    return (c["tipo_dato"] or "").lower() == "number"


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


def _botones(modelo: Formulario, bloque: str) -> list[dict]:
    """Botones visibles del bloque con su etiqueta tal cual; su acción la pone manual/ (WHEN-BUTTON-PRESSED)."""
    b = next((x for x in modelo.bloques if x.nombre.upper() == bloque), None)
    return [{"item": f"{bloque}.{i.nombre.upper()}", "etiqueta": i.etiqueta or i.nombre}
            for i in (b.items if b else []) if i.tipo == "boton" and visible(i)]


def _definicion_web(plan: dict, f: dict, bloques_api: list[dict], modelo: Formulario) -> dict:
    claves = {c["item"]: (p["bloque"], c["clave"]) for p in plan["pantallas"] for c in p["campos"]}
    claves.update({x["item"]: (x["item"].split(".")[0], x["clave"]) for x in plan["parametros_pantalla"]})
    filtro = lambda x: {"param": x["param"], "fuente": x["fuente"], "bloque": x["item"].split(".")[0],
                        "clave": claves.get(x["item"], ("", _clave(x["item"].split(".")[-1])))[1]}
    lov_web = lambda lv, retorno: {"ruta": f"{f['ruta_api']}/lov/{_seg(lv['lov'])}", "retorno": retorno,
                                   "binds": [filtro(x) for x in lv["binds"]]}
    param_de = {x["item"]: x["param"] for x in plan["parametros_pantalla"]}
    lovs_par = {lv["lov"]: lv for lv in plan["lovs_parametros"]}
    bloques = []
    for p, b in zip(plan["pantallas"], bloques_api):
        lovs = {}
        for lv in p["lovs"]:
            retorno = {col: claves[item][1] for col, item in lv["retorno"].items()
                       if item in claves and claves[item][0] == p["bloque"]}
            lovs[lv["lov"]] = lov_web(lv, retorno)
        bloques.append({
            "bloque": p["bloque"],
            "ruta": f"{f['ruta_api']}/{b['seg']}",
            "operaciones": b["ops"],
            "filtros": [filtro(x) for x in p["filtros"]],
            "campos": [{
                "clave": c["clave"], "item": c["item"], "etiqueta": c["etiqueta"], "tipoDato": c["tipo_dato"],
                "longitud": c["longitud"], "obligatorio": c["obligatorio"], "visible": c["visible"],
                "soloLectura": c["solo_lectura"], "bd": bool(c["columna"]), "lista": c["lista"],
                "lov": c["lov"].upper() if c["lov"] and c["lov"].upper() in lovs else None,
                "copiaDe": ({"bloque": claves[c["copia_valor_de"].upper()][0], "clave": claves[c["copia_valor_de"].upper()][1]}
                            if c["copia_valor_de"] and c["copia_valor_de"].upper() in claves else None),
            } for c in map(_efectivo, p["campos"])],
            "lovs": lovs,
            "botones": _botones(modelo, p["bloque"]),
        })
    return {
        "formulario": plan["formulario"], "titulo": plan["titulo"],
        "parametros": [{"param": x["param"], "etiqueta": x["etiqueta"], "tipoDato": x["tipo_dato"], "longitud": x["longitud"],
                        "lov": lov_web(lovs_par[x["lov"]], {col: param_de[it] for col, it in lovs_par[x["lov"]]["retorno"].items()
                                                            if it in param_de}) if x.get("lov") else None}
                       for x in plan["parametros_pantalla"]],
        "bloques": bloques,
    }


def _trazabilidad(plan: dict, f: dict, mod_nombre: str, resueltas: dict) -> str:
    api = f"api/src/{f['mod']}/generado/{f['dir']}/{f['dir']}.service.ts"
    web = f"web/src/features/{f['mod']}/generado/{f['dir']}/definicion.ts"
    return trazabilidad(plan, mod_nombre, "react", "React + NestJS", resueltas,
                        lambda id_: api if id_.split(":")[0] in ("BLOQUE", "TRIGGER", "UNIDAD", "RELACION", "LOV", "GRUPO_REGISTROS") else web,
                        f"api/src/{f['mod']}/manual/{f['dir']}/reglas.ts", "Rutas relativas a `aplicacion/`.")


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
        nuevo = nuevo.replace("navGroups: [],", "navGroups: menuGenerado,", 1)
        if nuevo.count("menuGenerado") == 2:
            menu.write_text(nuevo, encoding="utf-8")
        else:
            avisos.append(f"{menu}: agregue `menuGenerado` (./generado) a navGroups")
    elif "navGroups: [{ items: menuGenerado }]," in s:  # enganche anterior (un solo grupo sin título)
        menu.write_text(s.replace("navGroups: [{ items: menuGenerado }],", "navGroups: menuGenerado,", 1), encoding="utf-8")
    return avisos


def _indices(app: Path, destino: Path) -> None:
    """generado.module.ts y el menú generado, con todos los formularios generados del cliente."""
    forms = []
    for m in sorted(destino.glob("*/generado/manifiesto_generado.json")):
        man = json.loads(m.read_text(encoding="utf-8"))
        forms += [{**x, "modulo": man["modulo"]} for x in man["formularios"]]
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
    def opcion(x: dict, sangria: str) -> str:
        return (f"{sangria}// Origen: FORMULARIO:{x['formulario']} (título de la ventana)\n"
                f"{sangria}{{ title: {json.dumps(x['titulo'], ensure_ascii=False)}, url: '/{x['mod']}/{x['dir']}' }},\n")

    grupos = ""
    for modulo in sorted({x["modulo"] for x in forms}):
        del_mod = sorted((x for x in forms if x["modulo"] == modulo), key=lambda x: (x.get("submodulo") or "", x["formulario"]))
        items = "".join(opcion(x, "      ") for x in del_mod if not x.get("submodulo"))
        for sub in sorted({x["submodulo"] for x in del_mod if x.get("submodulo")}):
            items += (f"      {{\n        title: {json.dumps(sub, ensure_ascii=False)},\n        items: [\n"
                      + "".join(opcion(x, "          ") for x in del_mod if x.get("submodulo") == sub) + "        ],\n      },\n")
        grupos += f"  {{\n    title: {json.dumps(modulo, ensure_ascii=False)},\n    items: [\n{items}    ],\n  }},\n"
    (app / "web/src/components/layout/data/generado.ts").write_text(
        "// Generado por legacy-extractor (generar --destino react). NO EDITAR: se reescribe en cada ejecución.\n"
        "// SUPUESTO: las opciones salen de los formularios generados con el título de su ventana, no de un menú de\n"
        "// Forms (los .mmb del cliente son barras de herramientas). Revisar contra el menú real (PENDIENTES.md).\n"
        "// Un grupo por módulo (modulos.yaml); un submódulo es una opción desplegable con sus formularios.\n"
        "import { type NavGroup } from '../types'\n\n"
        f"export const menuGenerado: NavGroup[] = [\n{grupos}]\n", encoding="utf-8")


def generar(salida: Path, objetivo: str, destino: Path) -> dict:
    app = destino / "aplicacion"
    if not (app / "api/src/main.ts").is_file() or not (app / "web/src/main.tsx").is_file():
        raise ErrorGenerar(f"No existe la app en {app}: créela desde react/plantillas/aplicacion/ (skill migrar-react, paso 3)")
    modulo, planes = cargar_planes(salida, objetivo)
    mod = _seg(modulo)
    man_mod = salida / "migracion" / f"manifiesto_{modulo}.json"
    submodulos = {a["id"].upper(): a["submodulo"] for a in json.loads(man_mod.read_text(encoding="utf-8"))["artefactos"]
                  if a.get("submodulo")} if man_mod.is_file() else {}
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

    formularios, tareas_ia, creados_manual, por_padre, avisos = list(otros), [], [], {}, []
    for plan in planes:
        dir_ = _seg(plan["formulario"])
        f = {"nombre": plan["formulario"], "titulo": plan["titulo"], "modulo": modulo, "mod": mod, "dir": dir_,
             "clase": _clase(plan["formulario"]), "ruta_api": f"/api/{mod}/{dir_}"}
        bloques = [_bloque_api(p, f) for p in plan["pantallas"]]
        lovs = {}
        for lv in [lv for p in plan["pantallas"] for lv in p["lovs"]] + plan["lovs_parametros"]:
            lovs.setdefault(lv["lov"], {**lv, "ident": _ident(lv["lov"]), "seg": _seg(lv["lov"]),
                                        "binds_ts": "{ " + ", ".join(f"{x['param']}: valor(q.{x['param']})" for x in lv["binds"]) + " }"
                                        if lv["binds"] else "{}"})
        ctx = {"f": f, "bloques": bloques, "lovs": list(lovs.values())}
        f_modelo = ADAPTADOR_DOCUMENTO.validate_json(
            (salida / "modelo/formulario" / f"{plan['formulario']}.json").read_text(encoding="utf-8")).artefacto
        definicion = _definicion_web(plan, f, bloques, f_modelo)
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
        resueltas = _filas_manual(destino / modulo / f"TRAZABILIDAD_{plan['formulario']}.md")
        avisos += avisos_manual(plan, resueltas, modulo)
        tareas_ia += tareas(plan, f_modelo, por_padre, resueltas,
                           {"api": f"api/src/{mod}/manual/{dir_}/reglas.ts", "web": f"web/src/features/{mod}/manual/{dir_}/reglas.ts"})
        (carpeta_mod / f"TRAZABILIDAD_{plan['formulario']}.md").write_text(
            _trazabilidad(plan, f, modulo, resueltas), encoding="utf-8")
        formularios.append({
            **{k: f[k] for k in ("nombre", "titulo", "modulo", "mod", "dir", "clase")}, "formulario": plan["formulario"],
            **({"submodulo": sm} if (sm := submodulos.get(f"FORMULARIO:{plan['formulario']}")) else {}),
            "ruta_web": f"/{mod}/{dir_}", "ruta_api": f["ruta_api"], "archivos": sorted(archivos), **conteo(plan, resueltas),
            "patrones": dict(sorted(Counter(e["patron"] for e in plan["elementos"].values() if e.get("patron")).items())),
        })
    formularios.sort(key=lambda x: x["formulario"])
    tareas_previas = [t for t in json.loads((carpeta_mod / "TAREAS_IA.json").read_text(encoding="utf-8"))["tareas"]
                      if t["formulario"] in {x["formulario"] for x in otros}] if otros and (carpeta_mod / "TAREAS_IA.json").is_file() else []
    (carpeta_mod / "TAREAS_IA.json").write_text(json.dumps(
        {"formato_tareas": FORMATO, "modulo": modulo, "destino": "react", "tareas": tareas_previas + tareas_ia},
        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifiesto = {"formato_manifiesto_generado": FORMATO, "modulo": modulo, "destino": "react", "formularios": formularios}
    if paquetes_bd := copiar_paquetes(salida, cargar_planes(salida, modulo)[1], destino / modulo / "sql"):
        manifiesto["paquetes_bd"] = paquetes_bd
    (carpeta_mod / "manifiesto_generado.json").write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _indices(app, destino)
    return {**manifiesto, "avisos": avisos + _enganchar(app), "manual_creados": creados_manual, "tareas": len(tareas_previas) + len(tareas_ia)}
