"""Fase convertir con herramientas Oracle simuladas (scripts falsos).

Los scripts imitan el comportamiento verificado en la VM (context.md §5):
frmf2xml devuelve 1 con 'ERROR' si el .fmb está dañado y 0 si el archivo no existe;
frmcmp_batch devuelve 0 siempre y sin logon=NO solo imprime la ayuda.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
SCRIPT = RAIZ / "convert" / "convertir.py"

_spec = importlib.util.spec_from_file_location("convertir", SCRIPT)
convertir = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(convertir)

FRMF2XML = r'''
import os, sys, time
from pathlib import Path
with open(os.environ["LX_PRUEBA_CONTADOR"], "a") as f:
    f.write(sys.argv[-1] + "\n")
print("Oracle Forms 12.2.1 Forms to XML Tool")
nombre = sys.argv[-1]
if not Path(nombre).exists():
    print("File %s does not exist" % nombre); sys.exit(0)
print("Processing module " + nombre)
texto = Path(nombre).read_text()
if "ROTO" in texto:
    print("ERROR - an exception has been encountered:\nFailed to load fmb"); sys.exit(1)
if "LENTO" in texto:
    time.sleep(30)
stem, ext = nombre.rsplit(".", 1)
etiqueta = "�" if "UFFFD" in texto else "ñ"
salida = "%s_%s.xml" % (stem, ext)
Path(salida).write_text('<Module version="122010400"><FormModule Name="%s" Label="%s" nls="%s" lc="%s" fp="%s"/></Module>'
                        % (stem, etiqueta, os.environ["NLS_LANG"], os.environ.get("LC_ALL"), os.environ["FORMS_PATH"]),
                        encoding="utf-8")
print("XML Module saved as " + salida)
'''

FRMCMP = r'''
import sys
from pathlib import Path
args = dict(a.split("=", 1) for a in sys.argv[1:])
if args.get("logon") != "NO":
    print("Usage: frmcmp_batch Module=<formname> Userid=<userid/password> [Parameters]."); sys.exit(0)
Path(args["module"].rsplit(".", 1)[0] + ".pld").write_text("PROCEDURE p IS BEGIN NULL; END;\n")
'''


def _herramienta(carpeta: Path, nombre: str, codigo: str) -> Path:
    ruta = carpeta / nombre
    ruta.write_text(f"#!{sys.executable}\n{codigo}", encoding="utf-8")
    ruta.chmod(0o755)
    return ruta


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    contador = tmp_path / "llamadas.txt"
    contador.write_text("")
    monkeypatch.setenv("LX_PRUEBA_CONTADOR", str(contador))
    monkeypatch.setenv("LX_FRMF2XML", str(_herramienta(bin_, "frmf2xml.sh", FRMF2XML)))
    monkeypatch.setenv("LX_FRMCMP", str(_herramienta(bin_, "frmcmp_batch.sh", FRMCMP)))
    monkeypatch.setenv("LX_RWCONVERTER", str(tmp_path / "no-existe"))
    monkeypatch.setenv("NLS_LANG", "SPANISH_SPAIN.WE8MSWIN1252")

    ent = tmp_path / "entrada"
    (ent / "sub carpeta").mkdir(parents=True)
    (ent / "ORDERS.fmb").write_text("ok")
    (ent / "sub carpeta" / "MENU.mmb").write_text("ok")
    (ent / "sub carpeta" / "LIB.pll").write_text("ok")
    (ent / "DANADO.fmb").write_text("ROTO")
    (ent / "PERDIDA.fmb").write_text("UFFFD")
    (ent / "REPORTE.rdf").write_text("ok")
    (ent / ".oculta").mkdir()
    (ent / ".oculta" / "X.fmb").write_text("ok")
    return ent, tmp_path / "salida", contador


def _manifiesto(salida: Path) -> dict:
    datos = json.loads((salida / "manifest_conversion.json").read_text(encoding="utf-8"))
    return {a["archivo"]: a for a in datos["archivos"]}


def test_convierte_aisla_fallos_y_reanuda(entorno):
    ent, sal, contador = entorno
    copia_cliente = sorted((p, p.read_bytes()) for p in ent.rglob("*") if p.is_file())

    assert convertir.convertir(ent, sal, timeout=20) == 1  # hay fallos, pero no se detiene
    m = _manifiesto(sal)
    assert list(m) == sorted(m)  # orden estable
    assert ".oculta/X.fmb" not in m

    ok = m["ORDERS.fmb"]
    assert ok["estado"] == "ok" and ok["salidas"] == ["ORDERS_fmb.xml"]
    assert ok["version_herramienta"] == "12.2.1" and ok["version_modulo"] == "122010400"
    xml = (sal / "ORDERS_fmb.xml").read_text(encoding="utf-8")
    assert 'nls="SPANISH_SPAIN.AL32UTF8"' in xml and 'lc="C.UTF-8"' in xml and str(ent) in xml
    assert m["sub carpeta/MENU.mmb"]["salidas"] == ["sub carpeta/MENU_mmb.xml"]
    assert m["sub carpeta/LIB.pll"]["salidas"] == ["sub carpeta/LIB.pld"]
    assert m["DANADO.fmb"]["estado"] == "error" and "Failed to load fmb" in m["DANADO.fmb"]["avisos"][0]
    assert m["PERDIDA.fmb"]["estado"] == "ok" and "U+FFFD" in m["PERDIDA.fmb"]["avisos"][0]
    assert m["REPORTE.rdf"]["estado"] == "herramienta_no_disponible"
    assert (sal / "logs" / "DANADO.fmb.log").is_file()
    assert not (sal / ".trabajo").exists()
    # Nada escrito en las carpetas del cliente.
    assert sorted((p, p.read_bytes()) for p in ent.rglob("*") if p.is_file()) == copia_cliente

    # Segunda ejecución: solo se reintentan los que fallaron; el manifiesto no cambia.
    antes = (sal / "manifest_conversion.json").read_bytes()
    contador.write_text("")
    convertir.convertir(ent, sal, timeout=20)
    assert contador.read_text().split() == ["DANADO.fmb"]
    assert (sal / "manifest_conversion.json").read_bytes() == antes

    # Archivo modificado -> se reconvierte.
    (ent / "ORDERS.fmb").write_text("ok v2")
    contador.write_text("")
    convertir.convertir(ent, sal, timeout=20)
    assert sorted(contador.read_text().split()) == ["DANADO.fmb", "ORDERS.fmb"]


def test_timeout(entorno):
    ent, sal, _ = entorno
    (ent / "ORDERS.fmb").write_text("LENTO")
    convertir.convertir(ent / "ORDERS.fmb", sal, timeout=1)
    assert _manifiesto(sal)["ORDERS.fmb"]["estado"] == "timeout"


def test_dry_run_no_escribe(entorno, capsys):
    ent, sal, contador = entorno
    assert convertir.convertir(ent, sal, dry_run=True) == 0
    assert not sal.exists() and contador.read_text() == ""
    assert "6 módulo(s)" in capsys.readouterr().out


def test_sintaxis_compatible_python36():
    # La VM de Oracle Linux 8 trae Python 3.6.8.
    ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 6))
