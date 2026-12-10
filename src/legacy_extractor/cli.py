"""Punto de entrada de la línea de comandos (argparse, solo biblioteca estándar)."""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path

import yaml
from pydantic import ValidationError

from . import __version__
from .model import ADAPTADOR_DOCUMENTO, SCHEMA_VERSION, Indice, escribir_esquema, ruta_esquema
from .pipeline import analizar, descubrir, resumen_consola

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------- comandos


def cmd_convertir(a: argparse.Namespace) -> int:
    # convertir.py vive fuera del paquete: se copia tal cual a la máquina con Oracle.
    script = RAIZ_PROYECTO / "convert" / "convertir.py"
    if not script.is_file():
        print(f"No se encontró {script}", file=sys.stderr)
        return 2
    args = [sys.executable, str(script), "--entrada", a.entrada, "--salida", a.salida, "--timeout", str(a.timeout)]
    args += ["--dry-run"] * a.dry_run + ["--forzar"] * a.forzar
    return subprocess.call(args)


def cmd_analizar(a: argparse.Namespace) -> int:
    try:
        ejec = analizar(Path(a.entrada), Path(a.salida), usar_cache=not a.sin_cache,
                        modulos=Path(a.modulos) if a.modulos else None)
    except (ValueError, yaml.YAMLError) as e:  # configuración de módulos inválida
        print(f"Error en --modulos: {e}", file=sys.stderr)
        return 2
    print(resumen_consola(ejec))
    return 1 if any(r.estado == "error" for r in ejec.archivos) else 0


def cmd_todo(a: argparse.Namespace) -> int:
    tipos = {t for _, t in descubrir(Path(a.entrada))}
    binarios = tipos & {"fmb", "mmb", "olb", "pll", "rdf"}
    convertidos = tipos & {"xml_forms", "xml_reporte", "pld"}
    print(f"Tipos encontrados: {', '.join(sorted(tipos)) or 'ninguno'}")
    if binarios and not convertidos:
        print(
            "Solo hay binarios. La fase 'convertir' necesita Oracle Forms/Reports (x86_64); "
            "en esta máquina se usa el extractor heurístico (confianza media/baja; los .rdf no se leen)."
        )
    a.sin_cache = False
    return cmd_analizar(a)


def _validar_archivo(ruta: Path) -> str | None:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return f"JSON ilegible: {e}"
    version = str(datos.get("schema_version", ""))
    if version.split(".")[0] != SCHEMA_VERSION.split(".")[0]:
        return f"schema_version {version!r} incompatible con {SCHEMA_VERSION}"
    try:
        if ruta.name == "indice.json":
            Indice.model_validate(datos)
        else:
            ADAPTADOR_DOCUMENTO.validate_python(datos)
    except ValidationError as e:
        return str(e)
    return None


def _jsons_modelo(ruta: Path) -> list[Path]:
    if ruta.is_file():
        return [ruta]
    carpeta = ruta / "modelo" if (ruta / "modelo").is_dir() else ruta
    return sorted(carpeta.rglob("*.json"))


def cmd_validar(a: argparse.Namespace) -> int:
    archivos = _jsons_modelo(Path(a.ruta))
    if not archivos:
        print(f"No se encontraron JSON del modelo en {a.ruta}", file=sys.stderr)
        return 1
    fallos = 0
    for f in archivos:
        err = _validar_archivo(f)
        if err:
            fallos += 1
            print(f"INVÁLIDO  {f}\n{err}\n")
    print(f"{len(archivos) - fallos} válidos, {fallos} inválidos (esquema {SCHEMA_VERSION}).")
    return 1 if fallos else 0


def _diferencias(a, b, ruta: str = "$", limite: int = 20) -> list[str]:
    if type(a) is not type(b):
        return [f"{ruta}: {a!r} -> {b!r}"]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{ruta}.{k}: (nuevo)")
            elif k not in b:
                out.append(f"{ruta}.{k}: (eliminado)")
            else:
                out += _diferencias(a[k], b[k], f"{ruta}.{k}", limite)
            if len(out) >= limite:
                break
        return out[:limite]
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{ruta}: {len(a)} elementos -> {len(b)}"]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += _diferencias(x, y, f"{ruta}[{i}]", limite)
            if len(out) >= limite:
                break
        return out[:limite]
    return [] if a == b else [f"{ruta}: {a!r} -> {b!r}"]


def _archivos_salida(c: Path) -> set[str]:
    """Todo lo generado salvo la caché y reporte_ejecucion.json (lleva fechas a propósito)."""
    return {p.relative_to(c).as_posix() for p in c.rglob("*")
            if p.is_file() and p.relative_to(c).parts[0] != ".cache" and p.name != "reporte_ejecucion.json"}


def _diferencias_texto(a: str, b: str) -> list[str]:
    la, lb = a.splitlines(), b.splitlines()
    for n, (x, y) in enumerate(zip(la, lb), 1):
        if x != y:
            return [f"línea {n}: {x!r} -> {y!r}"]
    return [f"{len(la)} líneas -> {len(lb)}"]


def cmd_comparar(a: argparse.Namespace) -> int:
    ca, cb = Path(a.salida_a), Path(a.salida_b)
    for c in (ca, cb):
        if not (c / "modelo").is_dir():
            print(f"No existe {c / 'modelo'}", file=sys.stderr)
            return 2
    fa, fb = _archivos_salida(ca), _archivos_salida(cb)
    cambios = 0
    for rel in sorted(fa - fb):
        print(f"- solo en A: {rel}")
        cambios += 1
    for rel in sorted(fb - fa):
        print(f"+ solo en B: {rel}")
        cambios += 1
    for rel in sorted(fa & fb):
        ta, tb = (ca / rel).read_bytes(), (cb / rel).read_bytes()
        if ta == tb:
            continue
        if rel.endswith(".json"):
            difs = _diferencias(json.loads(ta), json.loads(tb)) or ["mismo contenido, distinto formato"]
        else:
            difs = _diferencias_texto(ta.decode("utf-8", "replace"), tb.decode("utf-8", "replace"))
        cambios += 1
        print(f"~ {rel}")
        for d in difs:
            print(f"    {d}")
    print(f"{cambios} archivo(s) con diferencias." if cambios else "Sin diferencias.")
    return 1 if cambios else 0


def cmd_db_extraer(a: argparse.Namespace) -> int:
    from .extractors.db import extraer_esquemas

    esquemas = [e.strip().upper() for e in a.esquemas.split(",") if e.strip()]
    try:
        return extraer_esquemas(Path(a.salida), esquemas)
    except RuntimeError as e:  # credenciales faltantes
        print(f"Error: {e}", file=sys.stderr)
        return 2


def cmd_esquema(a: argparse.Namespace) -> int:
    destino = Path(a.salida) if a.salida else ruta_esquema(RAIZ_PROYECTO)
    print(f"Esquema {SCHEMA_VERSION} escrito en {escribir_esquema(destino)}")
    return 0


# --------------------------------------------------------------------------- parser


def cmd_cobertura(a: argparse.Namespace) -> int:
    from .cobertura import comparar, elementos, ids_trazabilidad
    from .model import Formulario, Menu

    artefacto = ADAPTADOR_DOCUMENTO.validate_json(Path(a.modelo).read_text(encoding="utf-8")).artefacto
    if not isinstance(artefacto, (Formulario, Menu)):
        print(f"cobertura solo admite formularios y menús, no {artefacto.tipo}", file=sys.stderr)
        return 2
    faltan, sobran = comparar(elementos(artefacto), ids_trazabilidad(Path(a.trazabilidad).read_text(encoding="utf-8")))
    for titulo, ids in (("Faltan", faltan), ("Sobran", sobran)):
        print(f"{titulo} ({len(ids)}):")
        for i in ids:
            print(f"  {i}")
    return 1 if faltan or sobran else 0


def cmd_clasificar(a: argparse.Namespace) -> int:
    from .patrones.catalogo import ErrorCatalogo, cargar
    from .patrones.clasificar import clasificar

    try:  # el catálogo se valida entero antes de procesar nada
        patrones = cargar(Path(a.catalogo), Path(a.cliente) if a.cliente else None)
    except ErrorCatalogo as e:
        print(f"Catálogo inválido: {e}", file=sys.stderr)
        return 2
    try:
        r = clasificar(Path(a.salida), patrones)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 2
    t = r["por_modulo"].get("TOTAL")
    print(f"{r['formularios']} formularios, {len(patrones)} patrones.")
    if t:
        for k in ("triggers", "unidades"):
            print(f"{k}: {t[k]['reconocidos']}/{t[k]['total']} reconocidos ({t[k]['pct']} %), líneas {t[k]['pct_lineas']} %")
    print(f"Salida: {Path(a.salida) / 'clasificacion'}")
    return 0


def cmd_planificar(a: argparse.Namespace) -> int:
    from .generacion.plan import planificar

    try:
        hechos = planificar(Path(a.salida), Path(a.cliente) if a.cliente else None)
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    print(f"{len(hechos)} planes en {Path(a.salida) / 'plan'}")
    return 0


def cmd_generar(a: argparse.Namespace) -> int:
    from .generacion.comun import ErrorGenerar

    if a.destino == "apex":
        from .generacion.emisores.apex import generar
    else:
        from .generacion.emisores.react import generar
    try:
        r = generar(Path(a.salida), a.objetivo, Path(a.destino_dir))
    except ErrorGenerar as e:
        print(e, file=sys.stderr)
        return 2
    print(f"Módulo {r['modulo']} → {Path(a.destino_dir) / r['modulo'] / 'generado'}")
    for x in r["formularios"]:
        e = x["elementos"]
        print(f"  {x['formulario']}: {e['total']} elementos, generado {e['generado']} ({x['pct_generado']} %), "
              f"pendiente-ia {e['pendiente_ia']}, pendiente-humano {e['pendiente_humano']}, "
              f"resuelto a mano {e['resuelto_manual']}")
    print(f"Tareas para la IA: {r['tareas']}. manual/ creados ahora: {len(r['manual_creados'])}")
    for aviso in r["avisos"]:
        print(f"AVISO: {aviso}", file=sys.stderr)
    return 0


def cmd_verificar(a: argparse.Namespace) -> int:
    from .verificar import ErrorVerificar, verificar

    try:
        r = verificar(Path(a.salida), a.modulo, a.destino, Path(a.destino_dir), a.build)
    except ErrorVerificar as e:
        print(e, file=sys.stderr)
        return 2
    for nombre, f in r["formularios"].items():
        print(f"  {nombre}: {len(f['diferencias'])} diferencias (sombra: {f['sombra']})")
    for k, v in r["modulo_comprobaciones"].items():
        print(f"  {k}: {v}")
    print(f"Diferencias: {r['total_diferencias']}. Informe: {Path(a.destino_dir) / a.modulo / 'VERIFICACION.md'}")
    return 1 if r["total_diferencias"] else 0


def cmd_patrones_proponer(a: argparse.Namespace) -> int:
    from .patrones.aprender import proponer

    if not (Path(a.salida) / "clasificacion").is_dir():
        print(f"No existe {Path(a.salida) / 'clasificacion'}: ejecute antes `clasificar`", file=sys.stderr)
        return 2
    r = proponer(Path(a.salida), Path(a.destino_dir), Path(a.catalogo))
    print("| candidato | forma | formularios | elementos | líneas | a mano |")
    for c in r:
        print(f"| {c['cid']} | {c['forma'][:60]} | {c['formularios']} | {c['elementos']} | {c['lineas']} | {c['resueltos_a_mano']} |")
    print(f"{len(r)} candidatos en {Path(a.catalogo) / 'candidatos'}")
    return 0


def cmd_patrones_promover(a: argparse.Namespace) -> int:
    from .patrones.aprender import ErrorPromover, promover

    try:
        ruta = promover(a.cid, a.capa, Path(a.catalogo), a.grupo)
    except ErrorPromover as e:
        print(f"No se promovió (el catálogo no cambió): {e}", file=sys.stderr)
        return 1
    print(f"Promovido: {ruta}")
    print("Siguiente: .venv/bin/pytest -q tests/test_patrones.py y legacy-extractor clasificar <salida>")
    return 0


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="legacy-extractor",
        description="Extracción y documentación determinista de sistemas Oracle Forms/Reports.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__} (esquema {SCHEMA_VERSION})")
    p.add_argument("-v", "--verbose", action="store_true", help="mensajes detallados")
    sub = p.add_subparsers(dest="comando", required=True, metavar="COMANDO")

    s = sub.add_parser("convertir", help="fase convertir (requiere Oracle Forms/Reports)")
    s.add_argument("--entrada", required=True)
    s.add_argument("--salida", required=True)
    s.add_argument("--dry-run", action="store_true", help="mostrar qué haría sin ejecutar nada")
    s.add_argument("--timeout", type=int, default=600, help="segundos máximos por archivo")
    s.add_argument("--forzar", action="store_true", help="reconvertir aunque no haya cambios")
    s.set_defaults(func=cmd_convertir)

    s = sub.add_parser("analizar", help="fase analizar: modelo canónico y documentación")
    s.add_argument("--entrada", required=True)
    s.add_argument("--salida", required=True)
    s.add_argument("--modulos", help="YAML de módulos funcionales (ver config/modulos.ejemplo.yaml); "
                   "sin él se propone una división automática por el grafo")
    s.add_argument("--sin-cache", action="store_true", help="reprocesar todo ignorando la caché")
    s.set_defaults(func=cmd_analizar)

    s = sub.add_parser(
        "db-extraer",
        help="instantánea del diccionario de datos (LX_DB_USER, LX_DB_PASSWORD, LX_DB_DSN)",
        description="Escribe <ESQUEMA>.lxbd.json por esquema. Copiar esos archivos a la carpeta de "
        "entrada de 'analizar'. Solo consultas SELECT.",
    )
    s.add_argument("--salida", required=True, help="carpeta donde escribir las instantáneas")
    s.add_argument("--esquemas", required=True, help="lista separada por comas")
    s.set_defaults(func=cmd_db_extraer)

    s = sub.add_parser("validar-modelo", help="validar JSON contra el esquema canónico")
    s.add_argument("ruta", help="carpeta de salida, carpeta modelo/ o un archivo JSON")
    s.set_defaults(func=cmd_validar)

    s = sub.add_parser("comparar", help="diferencias entre dos ejecuciones (modelo, grafo, docs, migración)")
    s.add_argument("salida_a")
    s.add_argument("salida_b")
    s.set_defaults(func=cmd_comparar)

    s = sub.add_parser("todo", help="detecta el tipo de archivos de una ruta y aplica lo que corresponda")
    s.add_argument("--entrada", required=True)
    s.add_argument("--salida", required=True)
    s.add_argument("--modulos", help="YAML de módulos funcionales")
    s.set_defaults(func=cmd_todo)

    s = sub.add_parser("cobertura", help="comprobar que TRAZABILIDAD.md cubre todo el formulario o menú")
    s.add_argument("modelo", help="modelo/<tipo>/<X>.json")
    s.add_argument("trazabilidad", help="TRAZABILIDAD.md")
    s.set_defaults(func=cmd_cobertura)

    s = sub.add_parser("clasificar", help="clasificar triggers y unidades de los formularios con el catálogo de patrones")
    s.add_argument("salida", help="carpeta de salida de todo/analizar")
    s.add_argument("--catalogo", default=str(Path(__file__).resolve().parents[2] / "patrones"),
                   help="carpeta del catálogo (base/, acselx/); por defecto patrones/ del proyecto")
    s.add_argument("--cliente", help="configuración del cliente (patrones/ y desactivar.yaml), p. ej. clientes/<c>/config")
    s.set_defaults(func=cmd_clasificar)

    s = sub.add_parser("planificar", help="plan neutral por formulario (modelo + clasificación) en <salida>/plan/")
    s.add_argument("salida")
    s.add_argument("--cliente", help="configuración del cliente (generacion.yaml), p. ej. clientes/<c>/config")
    s.set_defaults(func=cmd_planificar)

    s = sub.add_parser("generar", help="generar código de un módulo o formulario desde plan/ (destino react o apex)")
    s.add_argument("salida")
    s.add_argument("objetivo", help="MÓDULO o FORMULARIO")
    s.add_argument("--destino", choices=["react", "apex"], default="react")
    s.add_argument("--cliente", help="configuración del cliente (reservado; hoy la usa planificar)")
    s.add_argument("--destino-dir", required=True, help="carpeta del destino del cliente, p. ej. clientes/<c>/react o clientes/<c>/apex")
    s.set_defaults(func=cmd_generar)

    s = sub.add_parser("verificar", help="comprobar que lo generado + lo resuelto a mano cubre el plan de un módulo")
    s.add_argument("salida")
    s.add_argument("modulo", help="MÓDULO (carpeta de <destino-dir>)")
    s.add_argument("--destino", choices=["react", "apex"], required=True)
    s.add_argument("--destino-dir", required=True, help="clientes/<c>/react o clientes/<c>/apex")
    s.add_argument("--build", action="store_true", help="React: ejecutar npm run build en api/ y web/")
    s.set_defaults(func=cmd_verificar)

    s = sub.add_parser("patrones", help="aprender: proponer candidatos a patrón y promoverlos al catálogo")
    psub = s.add_subparsers(dest="accion", required=True, metavar="ACCIÓN")
    catalogo_defecto = str(Path(__file__).resolve().parents[2] / "patrones")
    s = psub.add_parser("proponer", help="candidatos desde lo resuelto a mano (TRAZABILIDAD_<FORM>.md) en patrones/candidatos/")
    s.add_argument("salida")
    s.add_argument("--destino-dir", required=True, help="clientes/<c>/react o clientes/<c>/apex")
    s.add_argument("--catalogo", default=catalogo_defecto)
    s.set_defaults(func=cmd_patrones_proponer)
    s = psub.add_parser("promover", help="pasar un candidato revisado al catálogo (es la aprobación humana)")
    s.add_argument("cid", help="carpeta del candidato en patrones/candidatos/")
    s.add_argument("--capa", choices=["base", "acselx"], required=True)
    s.add_argument("--grupo", help="subcarpeta de la capa (por defecto la del patrón reemplazado o aprendidos)")
    s.add_argument("--catalogo", default=catalogo_defecto)
    s.set_defaults(func=cmd_patrones_promover)

    s = sub.add_parser("esquema", help="regenerar el JSON Schema publicado")
    s.add_argument("--salida", help=f"por defecto schema/canonical-{SCHEMA_VERSION}.schema.json")
    s.set_defaults(func=cmd_esquema)
    return p


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
    )
    try:
        return args.func(args)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
