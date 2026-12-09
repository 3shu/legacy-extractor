"""Detectores de riesgo de migración por artefacto (paso 6).

Dos fuentes:
- Hallazgos del analizador PL/SQL de cualquier bloque de código del artefacto, agrupados por
  categoría (sesión, estado de paquete, bloqueo, seguridad, alto riesgo, SQL dinámico). El
  nivel es el mayor riesgo de los hallazgos agrupados.
- Reglas sobre la estructura: transacción de varios bloques (formulario), roles de menú,
  reporte complejo, código envuelto u objeto inválido (BD).

Deterministas: mismo artefacto, mismos riesgos y en el mismo orden. El paso 8 los consolida
en RIESGOS.md y en los manifiestos.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from pydantic import BaseModel

from ..model import Artefacto, Codigo, Formulario, Menu, ObjetoBD, Reporte, Riesgo, hijos

_RANGO = {"alto": 3, "medio": 2, "bajo": 1}

# categoría de hallazgo -> (tipo de riesgo, descripción)
_POR_CATEGORIA = {
    "sesion_bd": ("sesion", "Depende de la sesión de BD (USER, SYS_CONTEXT, LOGON...): con un pool de conexiones "
                  "la sesión es la del pool; pasar el usuario autenticado de forma explícita"),
    "estado_paquete": ("estado_paquete", "Variables de paquete: guardan estado por sesión; con un pool de conexiones "
                       "ese estado se comparte o se pierde entre peticiones"),
    "bloqueo": ("bloqueo", "Bloqueo explícito: revisar la duración de la transacción con un pool de conexiones"),
    "seguridad": ("seguridad", "Control de acceso en el código: llevarlo a la capa de autorización de la aplicación nueva"),
    "alto_riesgo": ("alto_riesgo", "Funciones sin equivalente directo en una aplicación web (archivos, host, OLE, timers...)"),
    "sql_dinamico": ("sql_dinamico", "SQL dinámico: dependencias ocultas y riesgo de inyección"),
}

_SESION_EN_DEFECTO = re.compile(r"\b(USER|UID|SYS_CONTEXT)\b", re.IGNORECASE)


def codigos(nodo: BaseModel, ruta: tuple[str, ...] = (), heredado: bool = True) -> Iterator[tuple[str, Codigo]]:
    """(ruta legible, código) de todos los bloques de código bajo `nodo`, en orden del modelo.

    heredado=False omite el código copiado del módulo padre (herencia.py): se migra una vez, con el padre.
    """
    if not heredado and (h := nodo.__dict__.get("hereda_de")) is not None and h.origen_codigo is not None:
        return
    for campo, v in hijos(nodo):
        if isinstance(v, Codigo):
            partes = ruta if campo == "codigo" else (*ruta, campo)
            yield "/".join(partes), v
        elif isinstance(v, BaseModel):
            nombre = v.__dict__.get("nombre")
            yield from codigos(v, (*ruta, nombre) if nombre else ruta, heredado)


def _por_hallazgos(a: Artefacto) -> list[Riesgo]:
    grupos: dict[str, tuple[str, list[str]]] = {}
    for ruta, codigo in codigos(a):
        for h in codigo.hallazgos:
            if h.categoria not in _POR_CATEGORIA:
                continue
            nivel, evidencias = grupos.get(h.categoria, ("bajo", []))
            if h.riesgo and _RANGO[h.riesgo] > _RANGO[nivel]:
                nivel = h.riesgo
            ev = f"{ruta or a.nombre} (línea {h.linea}): {h.simbolo}"
            if ev not in evidencias:
                evidencias.append(ev)
            grupos[h.categoria] = (nivel, evidencias)
    return [
        Riesgo(tipo=_POR_CATEGORIA[c][0], nivel=n, descripcion=_POR_CATEGORIA[c][1], evidencias=e)
        for c, (n, e) in grupos.items()
    ]


def _formulario(f: Formulario) -> list[Riesgo]:
    dml = [
        b.nombre for b in f.bloques
        if not b.es_control and (b.permite_insercion or b.permite_actualizacion or b.permite_borrado)
    ]
    if len(dml) < 2:
        return []
    return [Riesgo(
        tipo="transaccion_multibloque", nivel="medio",
        descripcion="El COMMIT de Forms guarda todos los bloques en una sola transacción: la aplicación nueva debe "
                    "guardar estos bloques juntos en una sola transacción, no por separado",
        evidencias=[f"bloque {n}" for n in dml] + [f"relación {r.bloque_maestro} -> {r.bloque_detalle}" for r in f.relaciones],
    )]


def _menu(m: Menu) -> list[Riesgo]:
    items = [(s.nombre, i) for s in m.menus for i in s.items if i.roles]
    if not (m.usa_seguridad or m.roles or items):
        return []
    return [Riesgo(
        tipo="seguridad_menu", nivel="medio",
        descripcion="Seguridad de menú por roles de BD: llevar a la autorización de la aplicación (roles del usuario autenticado)",
        evidencias=(["usa_seguridad"] if m.usa_seguridad else [])
        + [f"rol {r}" for r in m.roles]
        + [f"{s}/{i.nombre}: {', '.join(i.roles)}" for s, i in items],
    )]


def _reporte(r: Reporte) -> list[Riesgo]:
    from .complejidad import config  # import local: complejidad importa este módulo

    umbrales = config()["reporte_complejo"]

    def contar_formato(nodos) -> int:
        return sum((n.trigger_formato is not None) + contar_formato(n.hijos) for n in nodos)

    medidas = {
        "consultas": len(r.consultas),
        "grupos": len(r.grupos),
        "columnas calculadas": sum(c.tipo in ("formula", "resumen", "placeholder") for g in r.grupos for c in g.columnas),
        "triggers de formato": contar_formato(r.layout),
    }
    excedidas = [f"{k}: {v} (umbral {umbrales[k]})" for k, v in medidas.items() if v >= umbrales[k]]
    if not excedidas:
        return []
    return [Riesgo(
        tipo="reporte_complejo", nivel="medio",
        descripcion="Reporte complejo: varias consultas, grupos anidados o lógica de formato; migrar con pruebas de salida",
        evidencias=excedidas,
    )]


def _objeto_bd(o: ObjetoBD) -> list[Riesgo]:
    riesgos = []
    sesion = [f"{c.nombre} DEFAULT {c.valor_defecto}" for c in o.columnas if c.valor_defecto and _SESION_EN_DEFECTO.search(c.valor_defecto)]
    if sesion:
        riesgos.append(Riesgo(tipo="sesion", nivel="alto", descripcion=_POR_CATEGORIA["sesion_bd"][1], evidencias=sesion))
    if o.propiedades.get("envuelto") == "si":
        riesgos.append(Riesgo(
            tipo="codigo_envuelto", nivel="alto",
            descripcion="Código envuelto (wrap): la lógica no se puede leer desde el diccionario; pedir la fuente al cliente",
        ))
    if o.estado and o.estado != "VALID":
        riesgos.append(Riesgo(
            tipo="objeto_invalido", nivel="medio",
            descripcion="El objeto no compila en la BD: confirmar si sigue en uso antes de migrarlo",
            evidencias=[f"estado {o.estado}"],
        ))
    return riesgos


_POR_TIPO = {"formulario": _formulario, "menu": _menu, "reporte": _reporte, "objeto_bd": _objeto_bd}


def detectar(a: Artefacto) -> list[Riesgo]:
    """Riesgos del artefacto: primero los de estructura, después los de código."""
    regla = _POR_TIPO.get(a.tipo)
    return (regla(a) if regla else []) + _por_hallazgos(a)
