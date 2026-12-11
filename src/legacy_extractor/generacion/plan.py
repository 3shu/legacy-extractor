"""Fase planificar: modelo + clasificación → <salida>/plan/<FORM>.json (neutral al destino).

Qué hace cada pantalla, sin decir cómo en React o APEX (diseño 2026-12-09-pipeline-hibrido §4.2):

- pantallas: una por bloque de datos (tabla o vista con nombre) con arquetipo, operaciones, filtros, campos,
  lookups (POST-QUERY reconocidos) y LOVs con consulta estática;
- parametros_pantalla: ítems de bloques sin datos que filtran otros bloques (p. ej. :B0.CODCLI en un WHERE);
- elementos: cada id de `cobertura` → vía `generado` (patrón o estructura), `pendiente_ia` o `pendiente_humano`.
  Los riesgos altos de analysis/riesgos.py y lo que no tiene equivalente (timers, reportes, WebUtil) van a humano.

Determinista: sin fechas; se borra y reescribe `plan/` entero.
"""

from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

import yaml

from ..analysis.riesgos import codigos
from ..cobertura import _triggers, elementos as ids_cobertura
from ..model import ADAPTADOR_DOCUMENTO, Bloque, Formulario, Item, ObjetoBD
from ..plsql.lexer import tokenizar
from .paquetes import cargar_bd, extraer

FORMATO = "1"
_SECUNDARIOS = ("GLOBAL", "SYSTEM", "PARAMETER")

# Patrones cuyo comportamiento cubre la estructura generada (listado + modal, maestro-detalle, LOV, filtro de
# errores, diálogo de confirmación). Lo demás reconocido (delegación, validaciones, asignaciones) va a la IA.
CUBIERTOS = {
    "tecla_desactivada": "sin efecto: la tecla no existe en la web",
    "trigger_sin_efecto": "sin efecto",
    "procedimiento_vacio": "sin efecto",
    "anula_proceso_estandar": "la operación estándar no se genera",
    "comprobar_exito": "los errores detienen la operación (filtro de errores)",
    "acciones_builtin": "navegación estándar: listado paginado + modal",
    "siguiente_con_lista": "campo con lista de valores",
    "relacion_poblar_detalles": "maestro-detalle: el detalle se consulta con la fila elegida del maestro",
    "relacion_impedir_borrado": "maestro-detalle: la FK de la BD rechaza el borrado (ORA-02292 → 409)",
    "relacion_limpiar_detalles": "maestro-detalle",
    "relacion_consultar_detalles": "maestro-detalle",
    "relacion_limpiar_todos": "maestro-detalle",
    "lookup_descripcion": "lookup ejecutado por fila al consultar",
    "acselx_on_error": "filtro de errores de la API",
    "acselx_on_error_simple": "filtro de errores de la API",
    "acselx_on_message": "mensajes de la app",
    "acselx_salir": "cerrar pantalla",
    "acselx_bloque_anterior": "navegación estándar",
    "acselx_cambio_pestana": "secciones de la pantalla",
    "acselx_borrar_confirmado": "borrado desde el modal",
    "acselx_fr_commit_form": "guardar desde el modal",
    "acselx_fr_execute_query": "consulta del listado",
    "acselx_alerta": "diálogo estándar",
    "acselx_fr_confirmar": "guardar/borrar desde el modal",
    "acselx_valida_si_no": "lista de valores S/N",
    "acselx_item_navegable": "habilitar campos (estado del modal)",
}


def _texto(s: str | None) -> str | None:
    """frmf2xml escapa dos veces los saltos de línea (&amp;#10;): el modelo trae '&#10;' literal."""
    return html.unescape(s) if s is not None else None


def _clave(nombre: str) -> str:
    """CODPROD → codprod, MTOREA_RETENCION → mtoreaRetencion (clave JSON/TypeScript del campo)."""
    p = [x for x in nombre.lower().split("_") if x]
    return (p[0] + "".join(x.capitalize() for x in p[1:])) if p else nombre.lower()


def _param(item: str) -> str:
    return re.sub(r"\W", "_", item.lower())


def es_de_datos(b: Bloque) -> bool:
    fd = b.fuente_datos
    return fd is not None and fd.tipo in ("tabla", "vista") and bool(fd.nombre)


def visible(i: Item) -> bool:
    return bool(i.canvas) and i.propiedades.get("Visible", "true").lower() != "false"


def _config(cliente: Path | None) -> dict:
    ruta = cliente / "generacion.yaml" if cliente else None
    if not ruta or not ruta.is_file():
        return {"bloques_estandar": {}, "bloques_humano": {}, "extraer_paquetes": False}
    d = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    if (not isinstance(d, dict) or set(d) - {"bloques_estandar", "bloques_humano", "extraer_paquetes"}
            or not isinstance(d.get("extraer_paquetes", False), bool)):
        raise ValueError(f"{ruta}: se esperaba {{bloques_estandar: {{BLOQUE: razón}}, bloques_humano: {{...}}, "
                         "extraer_paquetes: true|false}}")
    cfg = {k: {n.upper(): str(v) for n, v in (d.get(k) or {}).items()} for k in ("bloques_estandar", "bloques_humano")}
    return cfg | {"extraer_paquetes": d.get("extraer_paquetes", False)}


class _Form:
    """Índices del formulario para resolver referencias a ítems."""

    def __init__(self, f: Formulario, cfg: dict):
        self.f = f
        self.bloques = {b.nombre.upper(): b for b in f.bloques}
        self.items = {f"{b.nombre}.{i.nombre}".upper(): (b, i) for b in f.bloques for i in b.items}
        self.datos = {n for n, b in self.bloques.items() if es_de_datos(b)
                      and n not in cfg["bloques_estandar"] and n not in cfg["bloques_humano"]}

    def fuente(self, ref: str) -> str:
        """De dónde sale el valor de un ítem referenciado desde otro bloque."""
        blq = ref.split(".")[0]
        if blq in _SECUNDARIOS or ref not in self.items:
            return "desconocido"
        return "bloque" if blq in self.datos else "pantalla"


def _reescribir(texto: str, bloque: str, ctx: _Form, filtros: dict[str, dict], registro: bool = False) -> tuple[str, bool]:
    """WHERE / condición de relación → SQL con columnas del bloque y :parámetros. (sql, resuelto).
    registro=True (consulta de una LOV): un ítem del propio bloque es el valor del registro abierto (fuente
    `registro`), no su columna, y el texto se conserva tal cual (literales incluidos)."""
    toks = tokenizar(texto)
    salida, ok, k = [], True, 0
    while k < len(toks):
        t = toks[k]
        ref = None
        if t.tipo == "bind":
            ref, k = t.texto[1:].upper(), k + 1
        elif (t.tipo == "ident" and k + 2 < len(toks) and toks[k + 1].texto == "." and toks[k + 2].tipo == "ident"
              and f"{t.texto}.{toks[k + 2].texto}".upper() in ctx.items):
            ref, k = f"{t.texto}.{toks[k + 2].texto}".upper(), k + 3
        else:
            salida.append(t.texto)
            k += 1
            continue
        if ref.split(".")[0] == bloque and ref in ctx.items and not registro:
            _, item = ctx.items[ref]
            salida.append((item.columna or item.nombre).upper())
            continue
        fuente = "registro" if registro and ref.split(".")[0] == bloque and ref in ctx.items else ctx.fuente(ref)
        ok &= fuente != "desconocido"
        filtros.setdefault(_param(ref), {"param": _param(ref), "item": ref, "fuente": fuente})
        salida.append(f":{_param(ref)}")
    return ("".join(salida).strip() if registro else " ".join("".join(salida).split())), ok


def _familia(tipo: str | None) -> str | None:
    t = (tipo or "").upper()
    if not t:
        return None
    if t in ("NUMBER", "INTEGER", "FLOAT", "BINARY_DOUBLE", "BINARY_FLOAT") or t.startswith(("NUMBER", "INT")):
        return "numero"
    if t.startswith(("DATE", "TIMESTAMP", "DATETIME")):
        return "fecha"
    return "texto"


def _verificar(i: Item, columna: str | None, tabla: dict | None) -> tuple[dict | None, str]:
    """Columna de la instantánea de BD y si el tipo/longitud del .fmb coincide (sin_bd si no hay instantánea)."""
    if columna is None or tabla is None:
        return None, "sin_bd"
    c = tabla.get(columna)
    if c is None:
        return None, "columna_no_existe"
    bd = {"tipo_dato": c.tipo_dato, "longitud": c.longitud if _familia(c.tipo_dato) == "texto" else None,
          "precision": c.precision, "escala": c.escala, "nulo": c.nulo}
    igual = _familia(c.tipo_dato) == _familia(i.tipo_dato) and (bd["longitud"] is None or bd["longitud"] == i.longitud)
    return bd, "coincide" if igual else "difiere"


def _campo(b: Bloque, i: Item, tabla: dict | None = None) -> dict:
    columna = (i.columna or i.nombre).upper() if i.es_base_datos else None
    bd, verificado = _verificar(i, columna, tabla)
    return {
        "item": f"{b.nombre}.{i.nombre}".upper(),
        "clave": _clave(i.nombre),
        "columna": columna,
        "bd": bd,
        "tipo_verificado": verificado,
        "tipo": i.tipo,
        "tipo_dato": i.tipo_dato,
        "longitud": i.longitud,
        "obligatorio": bool(i.obligatorio),
        "mascara": i.mascara_formato,
        "lov": i.lov,
        "etiqueta": " ".join((_texto(i.etiqueta) or i.nombre).split()),
        "lista": [{"etiqueta": e.etiqueta, "valor": e.valor} for e in i.elementos_lista],
        "visible": visible(i),
        "solo_lectura": i.tipo == "display" or not i.es_base_datos,
        "copia_valor_de": i.copia_valor_de,
    }


def _lookup(b: Bloque, t, capturas: dict, ctx: _Form, filtros: dict) -> dict | None:
    """POST-QUERY reconocido como lookup_descripcion → código con binds de entrada (fila o filtro) y de salida."""
    destinos = {x.lstrip(":").upper() for k in ("destino", "destino_nulo") for x in _lista(capturas.get(k))}
    entradas, salidas = {}, {}
    for tok in tokenizar(t.codigo.texto):
        if tok.tipo != "bind":
            continue
        ref = tok.texto[1:].upper()
        if ref in destinos:
            if ref not in ctx.items or ref.split(".")[0] != b.nombre.upper():
                return None
            salidas[_param(ref)] = _clave(ctx.items[ref][1].nombre)
        elif ref.split(".")[0] == b.nombre.upper() and ref in ctx.items and ctx.items[ref][1].es_base_datos:
            entradas[_param(ref)] = {"campo": _clave(ctx.items[ref][1].nombre)}
        else:
            fuente = ctx.fuente(ref)
            if fuente == "desconocido":
                return None
            filtros.setdefault(_param(ref), {"param": _param(ref), "item": ref, "fuente": fuente})
            entradas[_param(ref)] = {"filtro": _param(ref)}
    codigo = "".join(f":{_param(x.texto[1:].upper())}" if x.tipo == "bind" else x.texto for x in tokenizar(t.codigo.texto))
    return {"codigo": codigo, "entradas": entradas, "salidas": salidas}


def _lista(v) -> list:
    return v if isinstance(v, list) else ([] if v is None else [v])


def _lov(nombre: str, ctx: _Form, bloque: str) -> dict | None:
    """LOV de un ítem de `bloque`; sus binds se reescriben como los filtros (None si alguno no se resuelve)."""
    lov = next((x for x in ctx.f.lovs if x.nombre.upper() == nombre.upper()), None)
    if lov is None:
        return None
    rg = next((g for g in ctx.f.grupos_registros if g.nombre.upper() == (lov.grupo_registros or "").upper()), None)
    if rg is None or rg.tipo != "consulta" or not rg.consulta or not rg.columnas:
        return None
    consulta = _texto(rg.consulta).strip().rstrip(";")
    binds: dict[str, dict] = {}
    if any(t.tipo == "bind" for t in tokenizar(consulta)):
        consulta, ok = _reescribir(consulta, bloque, ctx, binds, registro=True)
        if not ok:
            return None
    columnas = [c.nombre.upper() for c in rg.columnas]
    retorno = {}
    for m in lov.columnas:
        if m.item_retorno and m.item_retorno.upper() in ctx.items and m.columna.upper() in columnas:
            retorno[m.columna.upper()] = m.item_retorno.upper()
    return {"lov": lov.nombre.upper(), "grupo": rg.nombre.upper(), "titulo": lov.titulo, "consulta": consulta,
            "columnas": columnas, "retorno": retorno, "binds": sorted(binds.values(), key=lambda x: x["param"])}


def planificar_formulario(f: Formulario, clasif: dict, cfg: dict) -> dict:
    ctx = _Form(f, cfg)
    elementos_cl = clasif.get("elementos", {})
    triggers = {}
    for ts, nivel in [(f.triggers, "formulario")] + [(b.triggers, "bloque") for b in f.bloques] + \
                     [(i.triggers, "item") for b in f.bloques for i in b.items]:
        for id_, t in zip(_triggers(ts), ts):
            triggers[id_.upper()] = t
    # Rutas de riesgo alto (analysis/riesgos.py) → elementos a humano.
    rutas = {id(c): r for r, c in codigos(f)}
    alto = {ev.split(" (línea")[0] for r in f.riesgos if r.nivel == "alto" for ev in r.evidencias}
    pantallas, lovs_ok, anuladas = [], {}, {}
    for id_, r in elementos_cl.items():
        patron = (r.get("patron") or r.get("resultado_padre") or "").split("@")[0]
        if patron == "anula_proceso_estandar" and id_ in triggers:
            t = triggers[id_]
            op = {"ON-INSERT": "insertar", "ON-UPDATE": "actualizar", "ON-DELETE": "borrar", "ON-LOCK": None}.get(t.nombre.upper())
            if op:
                anuladas.setdefault(t.ambito.upper(), set()).add(op)
    lookups_ok: set[str] = set()
    parametros: dict[str, dict] = {}
    for b in f.bloques:
        n = b.nombre.upper()
        if n not in ctx.datos:
            continue
        filtros: dict[str, dict] = {}
        where, ok_where = _reescribir(_texto(b.where_defecto), n, ctx, filtros) if b.where_defecto else (None, True)
        relaciones, condiciones = [], []
        for rel in f.relaciones:
            if rel.bloque_detalle.upper() == n and rel.condicion:
                cond, ok = _reescribir(_texto(rel.condicion), n, ctx, filtros)
                ok_where &= ok
                condiciones.append(cond)
                relaciones.append({"relacion": rel.nombre.upper(), "maestro": rel.bloque_maestro.upper(),
                                   "borrado": rel.borrado})
        lookups = []
        for t in b.triggers:
            id_ = next(k for k, v in triggers.items() if v is t)
            r = elementos_cl.get(id_, {})
            if t.nombre.upper() == "POST-QUERY" and r.get("patron", "").startswith("lookup_descripcion@") and t.codigo:
                lk = _lookup(b, t, r.get("capturas", {}), ctx, filtros)
                if lk:
                    lookups.append({"origen": id_, "patron": r["patron"], **lk})
                    lookups_ok.add(id_)
        tabla_bd = cfg.get("_bd", {}).get(b.fuente_datos.nombre.upper()) if b.fuente_datos and b.fuente_datos.nombre else None
        campos = [_campo(b, i, tabla_bd) for i in b.items if i.tipo not in ("boton", "bean", "chart", "imagen", "ole")]
        lovs = []
        for c in campos:
            if c["lov"] and (lv := _lov(c["lov"], ctx, n)) and lv["lov"] not in {x["lov"] for x in lovs}:
                lovs.append(lv)
                lovs_ok[lv["lov"]] = lv["grupo"]
        no = anuladas.get(n, set())
        pantallas.append({
            "bloque": n,
            "arquetipo": clasif.get("bloques", {}).get(b.nombre, "crud_tabla"),
            "tabla": b.fuente_datos.nombre.upper(),
            "registros_visibles": b.registros_visibles,
            "where": " AND ".join(f"({c})" for c in dict.fromkeys(([where] if where else []) + condiciones)) or None,
            "filtros_resueltos": ok_where,
            "order_by": re.sub(r"(?i)^\s*order\s+by\s+", "", _texto(b.order_by_defecto)).strip() if b.order_by_defecto else None,
            "operaciones": {"consultar": b.permite_consulta is not False,
                            "insertar": bool(b.permite_insercion) and "insertar" not in no,
                            "actualizar": bool(b.permite_actualizacion) and "actualizar" not in no,
                            "borrar": bool(b.permite_borrado) and "borrar" not in no},
            "relaciones": relaciones,
            "filtros": sorted(filtros.values(), key=lambda x: x["param"]),
            "campos": campos,
            "lookups": lookups,
            "lovs": lovs,
        })
        for fl in filtros.values():
            if fl["fuente"] == "pantalla":
                b2, i2 = ctx.items[fl["item"]]
                parametros[fl["param"]] = {**fl, **{k: v for k, v in _campo(b2, i2).items() if k in ("clave", "etiqueta", "tipo_dato", "longitud")}}

    # Criterios de pantalla con LOV; sus binds al mismo bloque son otros criterios (se agregan si faltan).
    lovs_parametros: dict[str, dict] = {}
    cola = list(parametros.values())
    while cola:
        pr = cola.pop()
        b2, i2 = ctx.items[pr["item"]]
        lv = _lov(i2.lov, ctx, b2.nombre.upper()) if i2.lov else None
        pr["lov"] = lv["lov"] if lv else None
        if not lv:
            continue
        for bd in lv["binds"]:
            bd["fuente"] = "pantalla" if bd["fuente"] == "registro" else bd["fuente"]
            if bd["fuente"] == "pantalla" and bd["param"] not in parametros:
                b3, i3 = ctx.items[bd["item"]]
                parametros[bd["param"]] = {**bd, **{k: v for k, v in _campo(b3, i3).items() if k in ("clave", "etiqueta", "tipo_dato", "longitud")}}
                cola.append(parametros[bd["param"]])
        lovs_parametros.setdefault(lv["lov"], lv)
        lovs_ok[lv["lov"]] = lv["grupo"]

    salidas_lookup = {(p["bloque"], s) for p in pantallas for lk in p["lookups"] for s in lk["salidas"]}
    params_items = {p["item"] for p in parametros.values()}
    estado: dict[str, dict] = {}
    for id_ in ids_cobertura(f):
        tipo, _, resto = id_.partition(":")
        estado[id_] = _via(tipo, resto, id_, f, ctx, cfg, elementos_cl, triggers, rutas, alto, lookups_ok,
                           lovs_ok, salidas_lookup, params_items)
    paquete = None
    if cfg.get("extraer_paquetes"):
        x = extraer(f, {"elementos": estado, "pantallas": pantallas}, cfg.get("_codigo_bd", {}))
        for id_, extra in x.elementos.items():
            estado[id_] = estado[id_] | extra
            if "paquete" in extra:
                pq = extra["paquete"]
                destino = f"{pq['nombre']}.{pq['procedimiento']}"
                estado[id_]["razon"] = (f"extraído a {destino} (unidad privada del paquete: sin llamada desde el destino)"
                                        if pq.get("privada") else f"extraído a {destino}: conectar la llamada")
        if x.pks is not None:
            paquete = x.paquete
            cfg.setdefault("_paquetes", {})[x.paquete] = (x.pks, x.pkb)
        cfg.setdefault("_avisos", []).extend(x.avisos)
    titulo = next((_texto(v.titulo) for v in f.ventanas if v.titulo and not v.nombre.upper().startswith("WEBUTIL")), None)
    return {
        "formato_plan": FORMATO,
        "formulario": f.nombre.upper(),
        "modulo": clasif.get("modulo", "SIN_MODULO"),
        "arquetipo": clasif.get("arquetipo"),
        "titulo": " ".join((titulo or f.titulo or f.nombre).split()),
        "parametros_pantalla": [parametros[k] for k in sorted(parametros)],
        "lovs_parametros": [lovs_parametros[k] for k in sorted(lovs_parametros)],
        "pantallas": pantallas,
        "elementos": estado,
        "pendientes_ia": [k for k, v in estado.items() if v["via"] == "pendiente_ia"],
        "pendientes_humano": [k for k, v in estado.items() if v["via"] == "pendiente_humano"],
        "paquete": paquete,
    }


def _via(tipo, resto, id_, f, ctx, cfg, cl, triggers, rutas, alto, lookups_ok, lovs_ok, salidas_lookup, params_items) -> dict:
    gen = lambda destino, patron=None: {"via": "generado", "destino": destino, **({"patron": patron} if patron else {})}
    ia = lambda razon: {"via": "pendiente_ia", "razon": razon}
    humano = lambda razon: {"via": "pendiente_humano", "razon": razon}
    blq = resto.split(".")[0] if tipo in ("BLOQUE", "ITEM") else None
    if tipo in ("TRIGGER", "UNIDAD"):
        r = cl.get(id_, {})
        e = triggers.get(id_) if tipo == "TRIGGER" else next((u for u in f.unidades_programa if f"UNIDAD:{u.nombre}".upper() == id_), None)
        if e is not None and e.codigo is not None and rutas.get(id(e.codigo)) in alto:
            return humano(f"riesgo alto en {rutas[id(e.codigo)]} (analysis/riesgos)")
        estado = r.get("estado")
        if estado == "sin_codigo":
            return gen("sin código")
        if estado == "no_extraido" or not r:
            return humano(r.get("razon") or "sin clasificar")
        patron = r.get("patron") or (r.get("resultado_padre") if "@" in str(r.get("resultado_padre")) else None)
        base = (patron or "").split("@")[0]
        if tipo == "TRIGGER" and e is not None:
            ambito = e.ambito.upper().split(".")[0]
            if ambito in cfg["bloques_humano"]:
                return humano(cfg["bloques_humano"][ambito])
            # Solo lo heredado del estándar: un trigger propio del formulario en ese bloque sigue pendiente.
            if ambito in cfg["bloques_estandar"] and estado == "heredado":
                return gen(cfg["bloques_estandar"][ambito] + " (heredado)")
        if base in CUBIERTOS and (base != "lookup_descripcion" or id_ in lookups_ok):
            return gen(CUBIERTOS[base] + (" (heredado)" if estado == "heredado" else ""), patron)
        if estado == "heredado":
            return ia(f"heredado de {r['heredado_de']} ({r.get('resultado_padre')})")
        if patron:
            return ia(f"{patron}: {r.get('categoria', '')} sin generador en este destino")
        return ia(r.get("razon", "no reconocido"))
    if blq in cfg["bloques_humano"]:
        return humano(cfg["bloques_humano"][blq])
    if blq in cfg["bloques_estandar"]:
        return gen(cfg["bloques_estandar"][blq])
    if tipo == "BLOQUE":
        if resto in ctx.datos:
            return gen("listado paginado + modal")
        if any(p.split(".")[0] == resto for p in params_items):
            return gen("parámetros de la pantalla")
        return ia("bloque sin datos (botones o campos de trabajo)")
    if tipo == "ITEM":
        b, i = ctx.items[resto]
        if resto in params_items:
            return gen("parámetro de la pantalla")
        if blq in ctx.datos:
            if i.tipo in ("boton", "bean", "chart", "imagen", "ole"):
                return ia(f"ítem {i.tipo}: su acción está en sus triggers")
            if i.es_base_datos:
                return gen("campo del listado y del modal")
            if (blq, _param(resto)) in salidas_lookup:
                return gen("campo calculado por lookup")
            return ia("ítem sin columna: su valor sale de código")
        return ia("ítem de un bloque sin datos")
    if tipo == "RELACION":
        rel = next(r for r in f.relaciones if r.nombre.upper() == resto)
        ok = rel.bloque_maestro.upper() in ctx.datos and rel.bloque_detalle.upper() in ctx.datos
        return gen("maestro-detalle") if ok else ia("relación con un bloque no generado")
    if tipo == "LOV":
        return gen("lista de valores del campo") if resto in lovs_ok else ia("LOV con binds o sin campo generado")
    if tipo == "GRUPO_REGISTROS":
        return gen("consulta de la LOV") if resto in lovs_ok.values() else ia("grupo de registros sin LOV generada")
    if tipo in ("TIMER", "OBJETO_REPORTE"):
        return humano("sin equivalente directo: " + ("timer" if tipo == "TIMER" else "reportes (.rdf) se migran después"))
    return ia(tipo.lower())


def planificar(salida: Path, cliente: Path | None = None) -> list[str]:
    """Escribe <salida>/plan/<FORM>.json para cada formulario clasificado. Devuelve los nombres."""
    clasificacion = salida / "clasificacion"
    if not clasificacion.is_dir():
        raise FileNotFoundError(f"No existe {clasificacion}: ejecute antes `clasificar`")
    cfg = _config(cliente)
    # Columnas de tablas y vistas de la instantánea de BD (db-extraer), si la hay: confirman tipos y longitudes.
    cfg["_bd"] = {}
    for ruta in sorted((salida / "modelo" / "objeto_bd").glob("*.json")):
        o = ADAPTADOR_DOCUMENTO.validate_json(ruta.read_text(encoding="utf-8")).artefacto
        if isinstance(o, ObjetoBD) and o.tipo_objeto in ("tabla", "vista"):
            cfg["_bd"].setdefault(o.nombre.upper(), {c.nombre.upper(): c for c in o.columnas})
    if cfg["extraer_paquetes"]:
        cfg["_codigo_bd"] = cargar_bd(salida)
    destino = salida / "plan"
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    hechos = []
    for ruta in sorted((salida / "modelo" / "formulario").glob("*.json")):
        f = ADAPTADOR_DOCUMENTO.validate_json(ruta.read_text(encoding="utf-8")).artefacto
        cl = clasificacion / f"{ruta.stem}.json"
        if not isinstance(f, Formulario) or not cl.is_file():
            continue
        plan = planificar_formulario(f, json.loads(cl.read_text(encoding="utf-8")), cfg)
        (destino / ruta.name).write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        hechos.append(plan["formulario"])
    for nombre, (pks, pkb) in sorted(cfg.get("_paquetes", {}).items()):
        (destino / "paquetes").mkdir(exist_ok=True)
        (destino / "paquetes" / f"{nombre}.pks").write_text(pks, encoding="utf-8")
        (destino / "paquetes" / f"{nombre}.pkb").write_text(pkb, encoding="utf-8")
    for aviso in cfg.get("_avisos", []):
        print(f"aviso: {aviso}")
    return hechos
