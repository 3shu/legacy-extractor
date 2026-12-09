"""Extractor de librerías PL/SQL en texto (.pld) generadas con `frmcmp_batch script=YES`.

Formato verificado en la VM (Forms 12.2.1.4, 2026-11-27, ida y vuelta .pld -> .pll -> .pld
en /u01/prueba_paso4):
- Al inicio, una línea `.attach LIBRARY <NOMBRE> END NOCONFIRM` por librería adjunta: sin ruta
  aunque se haya adjuntado con ruta, y en orden inverso al de adjuntar. También se acepta la
  forma de entrada de `parse=YES`: `.ATTACH LIB <nombre|ruta> START`.
- Después, las unidades de programa en orden alfabético, separadas por dos líneas vacías.
  Esas líneas vacías NO sirven para separar: el código puede tener líneas vacías propias y
  subprogramas anidados en la columna 1 (verificado). Las unidades se delimitan contando
  bloques sobre los tokens del lexer.
- Los comentarios fuera de las unidades se pierden en la ida y vuelta.
- No trae nombre de módulo ni versión de Forms: el nombre sale del nombre del archivo.

SUPUESTO: el .pld se escribe en el juego de caracteres de NLS_LANG (convertir.py fija AL32UTF8);
si no es UTF-8 válido se lee como WE8MSWIN1252.
SUPUESTO: `rwconverter stype=pllfile dtype=pldfile` produce el mismo formato (sin Reports en la VM).
"""

from __future__ import annotations

import re
from pathlib import Path

from ..model import Artefacto, Codigo, Libreria, NoExtraido, Origen, UnidadPrograma
from ..plsql.analyzer import analizar
from ..plsql.lexer import Token, significativos
from ..plsql.unidades import delimitar

_ATTACH = re.compile(r"^\.attach\s+(?:LIBRARY|LIB)\s+(\S+)", re.IGNORECASE)


def _leer(ruta: Path) -> tuple[str, list[NoExtraido]]:
    crudo = ruta.read_bytes()
    try:
        # Fin de línea de Windows -> \n (mismo texto que el XML, donde el parser ya lo normaliza).
        return crudo.decode("utf-8").replace("\r\n", "\n"), []
    except UnicodeDecodeError:
        return crudo.decode("cp1252", errors="replace").replace("\r\n", "\n"), [NoExtraido(
            campo="codificacion",
            razon="el .pld no es UTF-8; se leyó como WE8MSWIN1252 (SUPUESTO). Convertir con convertir.py (NLS_LANG=...AL32UTF8)",
        )]


class ExtractorPld:
    nombre = "pld"
    version = "3"
    tipos_archivo = ("pld",)

    def extraer(self, ruta: Path, relativa: str, sha256: str) -> list[Artefacto]:
        texto, ne = _leer(ruta)
        lineas = texto.splitlines(keepends=True)
        # Cabecera: líneas vacías y directivas `.attach`, antes de la primera unidad.
        adjuntas: list[str] = []
        cab = 0
        while cab < len(lineas) and (not lineas[cab].strip() or lineas[cab].startswith(".")):
            m = _ATTACH.match(lineas[cab])
            if m:
                adjuntas.append(re.sub(r"\.(pll|plx|pld)$", "", re.split(r"[\\/]", m[1])[-1], flags=re.IGNORECASE).upper())
            elif lineas[cab].strip():
                ne.append(NoExtraido(campo="directiva", razon=f"línea {cab + 1}: directiva no reconocida: {lineas[cab].strip()[:80]}"))
            cab += 1
        cuerpo = "".join(lineas[cab:])
        inicios = [0]
        for linea in lineas[cab:]:
            inicios.append(inicios[-1] + len(linea))

        def offset(t: Token) -> int:
            return inicios[t.linea - 1] + t.columna - 1

        ts = significativos(cuerpo)
        unidades, anidadas, sueltas = delimitar(ts)
        if not unidades and not adjuntas:
            raise ValueError("el .pld no contiene unidades de programa ni librerías adjuntas")
        locales = frozenset({n for _, n, _, _ in unidades} | anidadas)
        nombre_lib = Path(relativa).stem.upper()
        origen = lambda linea: Origen(fuente="pld", archivo=relativa, sha256=sha256, linea=linea)  # noqa: E731
        programas = []
        for tipo, nombre, i, fin in unidades:
            ne_u: list[NoExtraido] = []
            if fin is None:
                ne_u.append(NoExtraido(campo="codigo", razon="no se encontró el END de la unidad; se tomó hasta el final del archivo"))
            codigo = cuerpo[offset(ts[i]) : len(cuerpo) if fin is None else offset(ts[fin]) + 1]
            linea = ts[i].linea + cab
            programas.append(UnidadPrograma(
                nombre=nombre, origen=origen(linea), confianza="media" if fin is None else "alta", tipo=tipo,
                codigo=Codigo(texto=codigo, lineas=codigo.count("\n") + 1, linea_inicio_archivo=linea,
                              hallazgos=analizar(codigo, locales)),
                no_extraido=ne_u,
            ))
        if sueltas:
            ne.append(NoExtraido(campo="unidades_programa", razon="código fuera de toda unidad en las líneas " + ", ".join(str(n + cab) for n in sueltas[:10])))
        return [Libreria(
            id=f"libreria:{nombre_lib}", nombre=nombre_lib, origen=origen(1),
            confianza="media" if ne or any(u.confianza != "alta" for u in programas) else "alta",
            fuentes_usadas=["pld"], unidades_programa=programas, librerias_adjuntas=adjuntas, no_extraido=ne,
        )]
