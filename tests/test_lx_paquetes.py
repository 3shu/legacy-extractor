"""sombra/lx_paquetes.py (paso 12e): casos deterministas, comparación y prueba en vivo del fixture SINT_PKG."""

import os

import pytest

from sombra.lx_paquetes import casos, iguales, main
from test_paquetes import _conexion_admin, preparar_lx_sint
from test_planificar import FIXTURE_PAQ, _cfg_paquetes, preparar


def test_casos_deterministas_y_limitados():
    ps = [{"nombre": "p_a", "modo": "IN"}, {"nombre": "p_b", "modo": "IN OUT"}, {"nombre": "p_c", "modo": "OUT"}]
    c = casos(ps, {"p_a": [1, 2, 3, None], "p_b": list(range(10)) + [None]})
    assert len(c) == 20 and c == casos(ps, {"p_a": [1, 2, 3, None], "p_b": list(range(10)) + [None]})
    assert all(set(x) == {"p_a", "p_b"} for x in c) and c[0] == {"p_a": 1, "p_b": 0}


def test_casos_sin_entradas():
    assert casos([{"nombre": "p_c", "modo": "OUT"}], {}) == [{}]


def test_iguales_secuencia_solo_nulidad():
    assert iguales({"p_id": 5, "error": None}, {"p_id": 6, "error": None}, secuencia=True)
    assert not iguales({"p_id": 5, "error": None}, {"p_id": None, "error": None}, secuencia=True)
    assert not iguales({"p_x": 1, "error": None}, {"p_x": 1, "error": (20000, "m")}, secuencia=False)
    assert not iguales({"p_id": 5, "error": None}, {"p_id": 6, "error": None}, secuencia=False)


def test_fixture_en_vivo_cero_diferencias(tmp_path, monkeypatch):
    con = _conexion_admin("LX_SINT")
    cur = con.cursor()
    preparar_lx_sint(cur)
    cur.execute("SELECT COUNT(*) FROM lx_productos")
    if cur.fetchone()[0] == 0:
        cur.executemany("INSERT INTO lx_productos VALUES (:1, :2, :3, :4, :5, :6)",
                        [(1, 10, 0, 1, "A", 1), (2, 500, 0, 2, "B", None), (3, 80, 5, 1, "C", 2)])
        con.commit()
    monkeypatch.setenv("LX_PAQUETES_USUARIO", "system")
    monkeypatch.setenv("LX_PAQUETES_CONTRASENA", os.environ["LX_DB_ADMIN_PASSWORD"])
    monkeypatch.setenv("LX_PAQUETES_ESQUEMA", "LX_SINT")
    salida = preparar(tmp_path, _cfg_paquetes(tmp_path), FIXTURE_PAQ)
    assert main([str(salida), "SINT_PKG"]) == 0
    informe = (salida / "plan/paquetes/RESULTADOS_PAQUETE_SINT_PKG.md").read_text()
    assert "0 diferencias" in informe and "B01_CODIGO_WHEN_VALIDATE_ITEM" in informe
    assert "ORA-20000" in informe  # el caso del producto inexistente llega al error de los dos caminos
