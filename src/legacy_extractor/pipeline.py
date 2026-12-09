"""Fase "analizar": descubrimiento de archivos, caché por hash, extractores y registro.

Garantías:
- Idempotente: archivos en orden fijo, sin marcas de tiempo en el modelo; la carpeta
  modelo/ se regenera completa en cada ejecución.
- Reanudable: si el hash del archivo, el extractor y la versión del esquema no cambiaron,
  se reutiliza el resultado guardado en <salida>/.cache/.
- Robusto: un archivo que falla se registra con su error y el proceso continúa.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from . import __version__
from .analysis.grafo import completar_adjuntada_por, construir as construir_grafo
from .analysis.modulos import cargar_config
from .analysis.riesgos import detectar as detectar_riesgos
from .extractors.binario import ExtractorBinario
from .extractors.db import ExtractorBd
from .extractors.forms_xml import ExtractorFormsXml
from .extractors.pld import ExtractorPld
from .extractors.reports_xml import ExtractorReportsXml
from .herencia import resolver_herencia
from .merge import fusionar
from .render import generar as generar_salidas
from .model import (
    ADAPTADOR_DOCUMENTO,
    SCHEMA_VERSION,
    Artefacto,
    DocumentoArtefacto,
    EntradaIndice,
    Indice,
)

log = logging.getLogger("legacy_extractor")

BINARIOS = {".fmb": "fmb", ".mmb": "mmb", ".olb": "olb", ".pll": "pll", ".rdf": "rdf"}
SUFIJOS_XML_FORMS = ("_fmb.xml", "_mmb.xml", "_olb.xml")


def clasificar(ruta: Path) -> str | None:
    """Tipo de archivo de entrada, o None si no le interesa a la herramienta."""
    nombre = ruta.name.lower()
    sufijo = ruta.suffix.lower()
    if sufijo in BINARIOS:
        return BINARIOS[sufijo]
    if sufijo == ".pld":
        return "pld"
    if nombre.endswith(".lxbd.json"):
        return "bd"
    if sufijo != ".xml":
        return None
    if nombre.endswith(SUFIJOS_XML_FORMS):
        return "xml_forms"
    # Sin sufijo reconocible: se mira el inicio del archivo (la raíz del XML).
    try:
        cabeza = ruta.open("rb").read(4096).decode("latin-1").lower()
    except OSError:
        return "xml_desconocido"
    if "<module" in cabeza:
        return "xml_forms"
    if "<report" in cabeza:
        return "xml_reporte"
    return "xml_desconocido"


def descubrir(entrada: Path) -> list[tuple[Path, str]]:
    """Recorre la entrada recursivamente en orden estable (independiente del sistema)."""
    if entrada.is_file():
        tipo = clasificar(entrada)
        return [(entrada, tipo)] if tipo else []
    salida = []
    for ruta in sorted(entrada.rglob("*"), key=lambda p: p.relative_to(entrada).as_posix().lower()):
        # Un enlace roto se incluye para que quede registrado como error (no se omite en silencio).
        roto = ruta.is_symlink() and not ruta.exists()
        if (ruta.is_file() or roto) and not any(p.startswith(".") for p in ruta.relative_to(entrada).parts):
            tipo = clasificar(ruta)
            if tipo:
                salida.append((ruta, tipo))
    return salida


def sha256_archivo(ruta: Path) -> str:
    with ruta.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Extractor(Protocol):
    """Interfaz común de todos los extractores (oficial, BD, heurístico)."""

    nombre: str
    version: str
    tipos_archivo: tuple[str, ...]

    def extraer(self, ruta: Path, relativa: str, sha256: str) -> list[Artefacto]: ...


# Extractores registrados. Los .rdf no tienen extractor (formato binario distinto; usar rwconverter).
EXTRACTORES: list[Extractor] = [ExtractorFormsXml(), ExtractorPld(), ExtractorReportsXml(), ExtractorBd(), ExtractorBinario()]


def extractor_para(tipo: str, extractores: list[Extractor]) -> Extractor | None:
    return next((e for e in extractores if tipo in e.tipos_archivo), None)


class Cache:
    def __init__(self, carpeta: Path):
        self.carpeta = carpeta

    def _ruta(self, sha: str, ext: Extractor, rel: str) -> Path:
        # La ruta relativa va en la clave: el resultado la lleva en cada `origen.archivo`, y dos
        # archivos idénticos con distinto nombre no deben compartir artefactos.
        clave = hashlib.sha256(f"{sha}|{rel}|{ext.nombre}|{ext.version}|{SCHEMA_VERSION}".encode()).hexdigest()
        return self.carpeta / clave[:2] / f"{clave}.json"

    def leer(self, sha: str, ext: Extractor, rel: str) -> list[Artefacto] | None:
        ruta = self._ruta(sha, ext, rel)
        if not ruta.exists():
            return None
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            return [ADAPTADOR_DOCUMENTO.validate_python(d).artefacto for d in datos]
        except Exception:  # caché corrupta: se ignora y se reprocesa
            log.warning("Caché ilegible, se reprocesa: %s", ruta)
            return None

    def guardar(self, sha: str, ext: Extractor, rel: str, artefactos: list[Artefacto]) -> None:
        ruta = self._ruta(sha, ext, rel)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        datos = [DocumentoArtefacto(artefacto=a).model_dump(mode="json") for a in artefactos]
        tmp = ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        tmp.replace(ruta)  # escritura atómica: una interrupción no deja caché a medias


@dataclass
class RegistroArchivo:
    archivo: str
    tipo_archivo: str
    tamano: int | None = None
    sha256: str | None = None
    extractor: str | None = None
    estado: str = "pendiente"  # ok | cache | error | sin_extractor
    mensaje: str | None = None
    artefactos: list[str] = field(default_factory=list)


@dataclass
class Ejecucion:
    entrada: str
    salida: str
    inicio: str
    fin: str | None = None
    duracion_s: float | None = None
    archivos: list[RegistroArchivo] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    def totales(self) -> dict[str, int]:
        t: dict[str, int] = {"archivos": len(self.archivos)}
        for r in self.archivos:
            t[r.estado] = t.get(r.estado, 0) + 1
        return t

    def a_dict(self) -> dict:
        return {
            "herramienta": "legacy-extractor",
            "version_herramienta": __version__,
            "schema_version": SCHEMA_VERSION,
            "entrada": self.entrada,
            "salida": self.salida,
            "inicio": self.inicio,
            "fin": self.fin,
            "duracion_s": self.duracion_s,
            "totales": self.totales(),
            "avisos": self.avisos,
            "archivos": [asdict(r) for r in self.archivos],
        }


def _nombre_archivo(nombre: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in nombre)


def escribir_modelo(artefactos: list[Artefacto], carpeta: Path, archivos: dict[str, list[str]] | None = None) -> Indice:
    if carpeta.exists():
        shutil.rmtree(carpeta)  # regenerar completo: sin restos de ejecuciones anteriores
    indice = Indice(herramienta="legacy-extractor", version_herramienta=__version__)
    for a in artefactos:
        # Nombre del archivo = id sin el prefijo del tipo (en BD el id distingue esquema y tipo de objeto).
        rel = f"{a.tipo}/{_nombre_archivo(a.id.split(':', 1)[1])}.json"
        destino = carpeta / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(
            DocumentoArtefacto(artefacto=a).model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        indice.artefactos.append(
            EntradaIndice(
                id=a.id,
                tipo=a.tipo,
                nombre=a.nombre,
                archivo_modelo=rel,
                archivos_origen=(archivos or {}).get(a.id, [a.origen.archivo]),
                fuentes_usadas=a.fuentes_usadas or [a.origen.fuente],
                confianza=a.confianza,
            )
        )
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "indice.json").write_text(indice.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return indice


def analizar(
    entrada: Path,
    salida: Path,
    extractores: list[Extractor] | None = None,
    usar_cache: bool = True,
    modulos: Path | None = None,
) -> Ejecucion:
    """Modelo canónico en <salida>/modelo y, a partir de él, grafo/, docs/ y migracion/."""
    extractores = EXTRACTORES if extractores is None else extractores
    cfg_modulos = cargar_config(modulos) if modulos else None  # error de configuración: antes de procesar nada
    t0 = time.perf_counter()
    ejec = Ejecucion(
        entrada=str(entrada),
        salida=str(salida),
        inicio=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    if not entrada.exists():
        raise FileNotFoundError(f"No existe la carpeta de entrada: {entrada}")
    salida.mkdir(parents=True, exist_ok=True)
    cache = Cache(salida / ".cache")
    base = entrada if entrada.is_dir() else entrada.parent
    # ponytail: todo el modelo en memoria (fusión, grafo y módulos lo necesitan completo). Medido (paso 9):
    # ~1,3 MB y ~13 ms por formulario de 200 ítems, lineal (1000 formularios: 1,3 GB, 13 s). Si un cliente
    # no cabe: escribir cada artefacto a modelo/ al extraerlo y recorrerlo desde disco en las fases siguientes.
    artefactos: list[Artefacto] = []

    for ruta, tipo in descubrir(entrada):
        rel = ruta.relative_to(base).as_posix()
        reg = RegistroArchivo(archivo=rel, tipo_archivo=tipo)
        ejec.archivos.append(reg)
        try:
            reg.tamano = ruta.stat().st_size
            reg.sha256 = sha256_archivo(ruta)
            ext = extractor_para(tipo, extractores)
            if ext is None:
                reg.estado = "sin_extractor"
                reg.mensaje = f"No hay extractor para el tipo '{tipo}'"
                continue
            reg.extractor = f"{ext.nombre}@{ext.version}"
            if reg.tamano == 0:
                raise ValueError("archivo vacío (¿conversión interrumpida o copia incompleta?)")
            resultado = cache.leer(reg.sha256, ext, rel) if usar_cache else None
            if resultado is not None:
                reg.estado = "cache"
            else:
                resultado = ext.extraer(ruta, rel, reg.sha256)
                cache.guardar(reg.sha256, ext, rel, resultado)
                reg.estado = "ok"
            reg.artefactos = [a.id for a in resultado]
            artefactos.extend(resultado)
        except Exception as e:  # robustez: registrar y seguir
            reg.estado = "error"
            reg.mensaje = f"{type(e).__name__}: {e}"
            log.error("Error en %s: %s", rel, reg.mensaje)

    elegidos, archivos = fusionar(artefactos, ejec.avisos)
    resolver_herencia(elegidos, ejec.avisos)
    for a in elegidos:
        a.riesgos = detectar_riesgos(a)
    grafo = construir_grafo(elegidos)
    completar_adjuntada_por(elegidos, grafo)
    indice = escribir_modelo(elegidos, salida / "modelo", archivos)
    asignacion = generar_salidas(elegidos, grafo, indice, salida, cfg_modulos)
    usados = set(asignacion.values())
    ejec.avisos += [f"módulo {m} de --modulos sin artefactos: revisar sus patrones" for m in (cfg_modulos or {}) if m not in usados]
    ejec.fin = datetime.now(timezone.utc).isoformat(timespec="seconds")
    ejec.duracion_s = round(time.perf_counter() - t0, 3)
    (salida / "reporte_ejecucion.json").write_text(
        json.dumps(ejec.a_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return ejec


def resumen_consola(ejec: Ejecucion) -> str:
    t = ejec.totales()
    lineas = [
        "Resumen de la ejecución",
        f"  Entrada:   {ejec.entrada}",
        f"  Salida:    {ejec.salida}",
        f"  Archivos:  {t['archivos']}  (procesados {t.get('ok', 0)}, desde caché {t.get('cache', 0)}, "
        f"sin extractor {t.get('sin_extractor', 0)}, con error {t.get('error', 0)})",
        f"  Duración:  {ejec.duracion_s} s",
    ]
    por_tipo: dict[str, int] = {}
    for r in ejec.archivos:
        por_tipo[r.tipo_archivo] = por_tipo.get(r.tipo_archivo, 0) + 1
    if por_tipo:
        lineas.append("  Por tipo:  " + ", ".join(f"{k}={v}" for k, v in sorted(por_tipo.items())))
    errores = [r for r in ejec.archivos if r.estado == "error"]
    if errores:
        lineas.append("  Errores:")
        lineas += [f"    - {r.archivo}: {r.mensaje}" for r in errores]
    if ejec.avisos:
        lineas.append("  Avisos:")
        lineas += [f"    - {a}" for a in ejec.avisos]
    return "\n".join(lineas)
