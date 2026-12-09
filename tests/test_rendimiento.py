"""Rendimiento con un sistema sintético (tests/generador.py), paso 9.

Por defecto 50 formularios para que la suite siga rápida; para medir en grande:
    LX_RENDIMIENTO_N=1000 .venv/bin/pytest -q -s tests/test_rendimiento.py
Los límites son holgados (detectan regresiones de orden de magnitud, no miden la máquina).
"""

import os
import time
import tracemalloc

from generador import generar

from legacy_extractor.cli import main
from legacy_extractor.pipeline import analizar

N = int(os.environ.get("LX_RENDIMIENTO_N", "50"))


def test_sistema_sintetico(tmp_path):
    e = tmp_path / "entrada"
    total = sum(generar(e, N, bloques=10, items=20).values())
    tracemalloc.start()
    t = time.perf_counter()
    ejec = analizar(e, tmp_path / "a")
    dt = time.perf_counter() - t
    pico = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(f"\n{N} formularios ({total} archivos): {dt:.1f} s con tracemalloc, pico {pico / 1e6:.0f} MB")
    assert ejec.totales() == {"archivos": total, "ok": total}
    assert pico / N < 5e6, "más de 5 MB por formulario de 200 ítems: ¿se retienen árboles XML?"
    assert dt / N < 0.5
    # Segunda ejecución desde caché: mismas salidas.
    ejec2 = analizar(e, tmp_path / "b")
    assert ejec2.totales()["ok"] == total
    analizar(e, tmp_path / "b")
    assert main(["comparar", str(tmp_path / "a"), str(tmp_path / "b")]) == 0
