#!/usr/bin/env python3
"""Fase CONVERTIR: binarios Oracle Forms/Reports -> XML / .pld.

Se ejecuta en la máquina que tiene Oracle Forms/Reports. Solo biblioteca estándar y
compatible con Python 3.6 (el de Oracle Linux 8).

  .fmb/.mmb/.olb -> frmf2xml OVERWRITE=YES            -> <nombre>_fmb.xml (etc.)
  .pll           -> frmcmp_batch script=YES logon=NO  -> <nombre>.pld
  .rdf           -> rwconverter dtype=xmlfile         -> <nombre>_rdf.xml

Cada módulo se copia a <salida>/.trabajo/ y la herramienta se ejecuta ahí: nunca se
escribe en las carpetas del cliente. La salida respeta la estructura de carpetas de la
entrada; stdout/stderr de cada archivo van a <salida>/logs/. El manifiesto
<salida>/manifest_conversion.json (sin marcas de tiempo) permite reanudar: un archivo
con el mismo sha256 y conversión correcta no se vuelve a convertir.

Variables de entorno:
  LX_FRMF2XML, LX_FRMCMP, LX_RWCONVERTER  ruta explícita de cada herramienta
  FORMS_INSTANCE / FORMS_BUILDER_HOME      se busca en <var>/bin antes que en PATH
  NLS_LANG    se conserva idioma_territorio y se fuerza el juego AL32UTF8
  LX_RW_USERID  usuario/clave@bd para rwconverter (opcional; va en un cmdfile temporal,
                nunca en la línea de comandos)
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
from pathlib import Path

MANIFIESTO = "manifest_conversion.json"
VERSION_MANIFIESTO = "1"
TIPOS = {".fmb": "frmf2xml", ".mmb": "frmf2xml", ".olb": "frmf2xml", ".pll": "frmcmp", ".rdf": "rwconverter"}
ES_WINDOWS = os.name == "nt"

# Nombres de cada herramienta por orden de preferencia.
NOMBRES = {
    "frmf2xml": ("frmf2xml.sh", "frmf2xml", "frmf2xml.bat"),
    "frmcmp": ("frmcmp_batch.sh", "frmcmp_batch", "frmcmp_batch.exe"),  # SUPUESTO: nombre .exe en Windows
    "rwconverter": ("rwconverter.sh", "rwconverter", "rwconverter.bat", "rwconverter.exe"),
}
VARIABLE = {"frmf2xml": "LX_FRMF2XML", "frmcmp": "LX_FRMCMP", "rwconverter": "LX_RWCONVERTER"}


# --------------------------------------------------------------------------- utilidades


def sha256(ruta):
    h = hashlib.sha256()
    with open(str(ruta), "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def escribir_json(ruta, datos):
    """Escritura atómica: un corte a mitad no deja un manifiesto corrupto."""
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(ruta))


def descubrir(entrada, excluir):
    """Módulos convertibles en orden estable; omite carpetas ocultas y la carpeta de salida."""
    encontrados = []
    for ruta in entrada.rglob("*"):
        rel = ruta.relative_to(entrada)
        if any(p.startswith(".") for p in rel.parts) or excluir in ruta.parents:
            continue
        if ruta.is_file() and ruta.suffix.lower() in TIPOS:
            encontrados.append(ruta)
    return sorted(encontrados, key=lambda p: p.relative_to(entrada).as_posix().lower())


def buscar_herramienta(clave):
    explicita = os.environ.get(VARIABLE[clave])
    if explicita:
        return explicita if Path(explicita).is_file() else None
    for var in ("FORMS_INSTANCE", "FORMS_BUILDER_HOME"):
        base = os.environ.get(var)
        if base:
            for nombre in NOMBRES[clave]:
                candidato = Path(base) / "bin" / nombre
                if candidato.is_file():
                    return str(candidato)
    for nombre in NOMBRES[clave]:
        encontrado = shutil.which(nombre)
        if encontrado:
            return encontrado
    return None


def entorno(carpetas_entrada):
    env = dict(os.environ)
    # Verificado en la VM (context.md §5): con otro juego de caracteres o un locale inválido
    # los caracteres no ASCII se pierden como U+FFFD.
    idioma = env.get("NLS_LANG", "").split(".")[0] or "AMERICAN_AMERICA"
    env["NLS_LANG"] = idioma + ".AL32UTF8"
    if ES_WINDOWS:
        # SUPUESTO: en Windows la JVM de frmf2xml toma la codificación de file.encoding.
        env.setdefault("JAVA_TOOL_OPTIONS", "-Dfile.encoding=UTF-8")
    else:
        env["LC_ALL"] = env["LANG"] = "C.UTF-8"
        env.setdefault("FORMS_API_TK_BYPASS", "TRUE")
        env["TERM"] = "vt220"  # frmcmp_batch sin terminal válida: FRM-91500
    rutas = [str(c) for c in carpetas_entrada]
    if env.get("FORMS_PATH"):
        rutas.append(env["FORMS_PATH"])
    env["FORMS_PATH"] = os.pathsep.join(rutas)
    return env


def comando(clave, herramienta, nombre, trabajo):
    """Devuelve (argumentos, argumentos_para_el_manifiesto)."""
    if clave == "frmf2xml":
        args = [herramienta, "OVERWRITE=YES", nombre]
    elif clave == "frmcmp":
        # Verificado en la VM: sin logon=NO solo imprime la ayuda.
        args = [herramienta, "module=" + nombre, "module_type=LIBRARY", "script=YES", "logon=NO", "batch=YES"]
    else:
        stem = nombre.rsplit(".", 1)[0]
        # SUPUESTO: sintaxis de Reports 12.2.1.3 (no hay Reports en la VM de pruebas).
        args = [herramienta, "batch=yes", "source=" + nombre, "stype=rdffile",
                "dest=" + stem + "_rdf.xml", "dtype=xmlfile", "overwrite=yes"]
        userid = os.environ.get("LX_RW_USERID")
        if userid:
            # SUPUESTO: rwconverter acepta userid dentro de CMDFILE.
            cmdfile = trabajo / ".lx_cmdfile.txt"
            fd = os.open(str(cmdfile), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write("userid=" + userid + "\n")
            args.append("cmdfile=" + cmdfile.name)
    return args, [Path(args[0]).name] + args[1:]


def ejecutar(args, cwd, env, timeout):
    """Devuelve (codigo, stdout, stderr, vencido). Mata todo el grupo de procesos al vencer."""
    extra = {} if ES_WINDOWS else {"start_new_session": True}
    proc = subprocess.Popen(args, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            universal_newlines=True, encoding="utf-8", errors="replace", **extra)
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err, False
    except subprocess.TimeoutExpired:
        if ES_WINDOWS:
            proc.kill()
        else:
            os.killpg(proc.pid, signal.SIGKILL)  # frmf2xml.sh lanza una JVM hija
        out, err = proc.communicate()
        return None, out, err, True


def version_herramienta(texto):
    m = re.search(r"Oracle Forms (\S+) Forms to XML Tool", texto) or re.search(r"Version (\d[\d.]*)", texto)
    return m.group(1) if m else None


def version_modulo(xml):
    with open(str(xml), "rb") as f:
        cabeza = f.read(4096).decode("latin-1")
    m = re.search(r"<Module\b[^>]*\bversion=\"(\d+)\"", cabeza)
    return m.group(1) if m else None


# --------------------------------------------------------------------------- conversión


def convertir_uno(modulo, rel, salida, env, timeout, herramientas):
    clave = TIPOS[modulo.suffix.lower()]
    entrada = {"archivo": rel, "sha256": sha256(modulo), "tamano": modulo.stat().st_size,
               "herramienta": clave, "salidas": [], "avisos": []}
    herramienta = herramientas[clave]
    if not herramienta:
        entrada.update(estado="herramienta_no_disponible",
                       avisos=["No se encontró {} (defina {} o FORMS_INSTANCE).".format(clave, VARIABLE[clave])])
        return entrada

    trabajo = salida / ".trabajo" / entrada["sha256"][:16]
    shutil.rmtree(str(trabajo), ignore_errors=True)
    trabajo.mkdir(parents=True)
    try:
        shutil.copy2(str(modulo), str(trabajo / modulo.name))
        args, visibles = comando(clave, herramienta, modulo.name, trabajo)
        codigo, out, err, vencido = ejecutar(args, trabajo, env, timeout)

        log = salida / "logs" / (rel + ".log")
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("$ {}\n--- stdout\n{}\n--- stderr\n{}\n".format(" ".join(visibles), out, err), encoding="utf-8")
        entrada.update(comando=visibles, codigo_salida=codigo, log=log.relative_to(salida).as_posix(),
                       version_herramienta=version_herramienta(out + err))

        # El código de salida no basta: frmf2xml devuelve 0 si el archivo no existe y
        # frmcmp_batch devuelve 0 siempre (verificado). Éxito = la herramienta dejó su archivo.
        generados = sorted(p for p in trabajo.iterdir()
                           if p.name != modulo.name and p.suffix.lower() in (".xml", ".pld"))
        destino = (salida / rel).parent
        destino.mkdir(parents=True, exist_ok=True)
        for g in generados:
            final = destino / g.name
            os.replace(str(g), str(final))
            entrada["salidas"].append(final.relative_to(salida).as_posix())
            if b"\xef\xbf\xbd" in final.read_bytes():
                entrada["avisos"].append("{} contiene U+FFFD: caracteres perdidos en la conversión "
                                         "(revise NLS_LANG y el locale).".format(g.name))
            if g.suffix.lower() == ".xml" and clave == "frmf2xml":
                entrada["version_modulo"] = version_modulo(final)
        if vencido:
            entrada["estado"] = "timeout"
            entrada["avisos"].append("Superó el límite de {} s.".format(timeout))
        elif generados and codigo == 0 and "ERROR" not in out:
            entrada["estado"] = "ok"
        else:
            entrada["estado"] = "error"
            lineas = [l for l in (out + "\n" + err).splitlines() if l.strip()]
            entrada["avisos"].append(lineas[-1] if lineas else "La herramienta no generó salida.")
    finally:
        shutil.rmtree(str(trabajo), ignore_errors=True)
    return entrada


def convertir(entrada, salida, dry_run=False, timeout=600, forzar=False):
    entrada, salida = entrada.resolve(), salida.resolve()
    if entrada.is_file():
        modulos = [entrada] if entrada.suffix.lower() in TIPOS else []
        entrada = entrada.parent
    else:
        modulos = descubrir(entrada, salida)
    herramientas = {c: buscar_herramienta(c) for c in VARIABLE}

    if dry_run:
        for m in modulos:
            clave = TIPOS[m.suffix.lower()]
            print("{:<12} {:<40} {}".format(clave, m.relative_to(entrada).as_posix(),
                                            herramientas[clave] or "(herramienta no encontrada)"))
        print("{} módulo(s). --dry-run: no se ejecutó nada.".format(len(modulos)))
        return 0

    salida.mkdir(parents=True, exist_ok=True)
    ruta_manifiesto = salida / MANIFIESTO
    previos = {}
    if ruta_manifiesto.is_file() and not forzar:
        try:
            previos = {a["archivo"]: a for a in json.loads(ruta_manifiesto.read_text(encoding="utf-8"))["archivos"]}
        except (ValueError, KeyError, TypeError):
            print("Aviso: manifiesto previo ilegible; se reconvierte todo.")

    env = entorno(sorted({m.parent for m in modulos}))
    resultados = {}
    for i, m in enumerate(modulos, 1):
        rel = m.relative_to(entrada).as_posix()
        previo = previos.get(rel)
        if (previo and previo.get("estado") == "ok" and previo.get("sha256") == sha256(m)
                and all((salida / s).is_file() for s in previo.get("salidas", []))):
            resultados[rel] = previo
            print("[{}/{}] sin cambios  {}".format(i, len(modulos), rel))
            continue
        try:
            r = convertir_uno(m, rel, salida, env, timeout, herramientas)
        except Exception as e:  # un archivo que falla nunca detiene la ejecución
            r = {"archivo": rel, "estado": "error", "salidas": [], "avisos": ["{}: {}".format(type(e).__name__, e)]}
        resultados[rel] = r
        print("[{}/{}] {:<11} {}{}".format(i, len(modulos), r["estado"], rel,
                                           "".join("\n      " + a for a in r["avisos"])))
        escribir_json(ruta_manifiesto, _manifiesto(resultados, herramientas))  # reanudable tras un corte

    escribir_json(ruta_manifiesto, _manifiesto(resultados, herramientas))
    shutil.rmtree(str(salida / ".trabajo"), ignore_errors=True)
    estados = [r["estado"] for r in resultados.values()]
    print("{} ok, {} con problemas. Manifiesto: {}".format(estados.count("ok"),
                                                           len(estados) - estados.count("ok"), ruta_manifiesto))
    return 0 if all(e == "ok" for e in estados) else 1


def _manifiesto(resultados, herramientas):
    return {
        "version_manifiesto": VERSION_MANIFIESTO,
        "herramientas": {c: (Path(h).name if h else None) for c, h in herramientas.items()},
        "archivos": [resultados[k] for k in sorted(resultados)],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description="Convierte módulos Oracle Forms/Reports a XML y .pld.")
    p.add_argument("--entrada", required=True, help="carpeta (o archivo) con .fmb/.mmb/.olb/.pll/.rdf")
    p.add_argument("--salida", required=True, help="carpeta de salida (se crea si no existe)")
    p.add_argument("--dry-run", action="store_true", help="mostrar qué haría sin ejecutar nada")
    p.add_argument("--timeout", type=int, default=600, help="segundos máximos por archivo (600)")
    p.add_argument("--forzar", action="store_true", help="reconvertir aunque el manifiesto diga que no cambió")
    a = p.parse_args(argv)
    entrada = Path(a.entrada)
    if not entrada.exists():
        print("No existe la entrada: {}".format(entrada), file=sys.stderr)
        return 2
    return convertir(entrada, Path(a.salida), a.dry_run, a.timeout, a.forzar)


if __name__ == "__main__":
    sys.exit(main())
