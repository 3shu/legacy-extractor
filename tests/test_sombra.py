"""Biblioteca común del modo sombra (sombra/lx_sombra.py). Sin BD: la API se simula con http.server."""

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from sombra.lx_sombra import NoCubre, Sombra, bind_items, iguales_dinero


def test_bind_items_reemplaza():
    assert bind_items(
        "SELECT x INTO :ORDERS.TOTAL FROM t WHERE id = :ORDERS.ORDER_ID AND y = :ORDERS.TOTAL"
    ) == (
        "SELECT x INTO :ORDERS__TOTAL FROM t WHERE id = :ORDERS__ORDER_ID AND y = :ORDERS__TOTAL",
        ["ORDERS__TOTAL", "ORDERS__ORDER_ID"],
    )


def test_bind_items_respeta_cadenas_y_comentarios():
    codigo, binds = bind_items("v := ':A.B'; -- :C.D\n x := :E.F;")
    assert codigo == "v := ':A.B'; -- :C.D\n x := :E__F;"
    assert binds == ["E__F"]


@pytest.mark.parametrize("variable", [":GLOBAL.USUARIO", ":SYSTEM.CURSOR_RECORD", ":PARAMETER.P1"])
def test_bind_items_globales_no_cubre(variable):
    with pytest.raises(NoCubre):
        bind_items(f"x := {variable};")


def test_bind_items_builtin_no_cubre():
    with pytest.raises(NoCubre) as e:
        bind_items("MESSAGE('x'); RAISE FORM_TRIGGER_FAILURE;")
    assert "MESSAGE" in e.value.motivo


def test_iguales_dinero():
    assert iguales_dinero(1.004, 1.0)
    assert not iguales_dinero(1.006, 1.0)
    assert not iguales_dinero(None, 1)


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def entorno(monkeypatch, tmp_path):
    monkeypatch.setenv("LX_SOMBRA_USUARIO", "u")
    monkeypatch.setenv("LX_SOMBRA_CONTRASENA", "p")
    return tmp_path


def test_api_caida_cuenta_como_diferencia(entorno, monkeypatch):
    monkeypatch.setenv("LX_SOMBRA_API", f"http://127.0.0.1:{_puerto_libre()}")
    s = Sombra("prueba", entorno)

    @s.caso("lista")
    def _():
        s.comparar("lista", 200, s.api("GET", "/api/x")[0])

    assert s.informe() == 1
    assert "DIFF" in (entorno / "RESULTADOS_SOMBRA_PRUEBA.md").read_text(encoding="utf-8")


def test_api_inicia_sesion_y_reusa_cookie(entorno, monkeypatch):
    logins = []

    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _responder(self, codigo, cuerpo, cabeceras=()):
            datos = json.dumps(cuerpo).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(datos)))
            for k, v in cabeceras:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(datos)

        def do_POST(self):
            cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            logins.append(cuerpo)
            self._responder(200, {"usuario": "U"}, [("Set-Cookie", "lx_sesion=abc; HttpOnly; Path=/")])

        def do_GET(self):
            if "lx_sesion=abc" in (self.headers.get("Cookie") or ""):
                self._responder(200, {"ok": True})
            else:
                self._responder(401, {"message": "sin sesión"})

    servidor = HTTPServer(("127.0.0.1", 0), Manejador)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("LX_SOMBRA_API", f"http://127.0.0.1:{servidor.server_address[1]}")
        s = Sombra("prueba", entorno)
        assert s.api("GET", "/api/x") == (200, {"ok": True})
        assert s.api("GET", "/api/x")[0] == 200
        assert logins == [{"usuario": "u", "contrasena": "p"}]
    finally:
        servidor.shutdown()


def test_no_cubre_no_es_diferencia(entorno):
    s = Sombra("prueba", entorno)

    @s.caso("navegacion")
    def _():
        raise NoCubre("built-in GO_BLOCK")

    assert s.informe() == 0
    assert "built-in GO_BLOCK" in (entorno / "RESULTADOS_SOMBRA_PRUEBA.md").read_text(encoding="utf-8")


def test_bind_items_funciones_de_bd_si_cubre():
    # USER, UID, SYS_CONTEXT y DBMS_* se evalúan en la BD como el usuario de sesión, igual que en Forms.
    codigo, binds = bind_items(
        "SELECT USER, UID, SYS_CONTEXT('USERENV','SESSION_USER') INTO :B.U, :B.I, :B.S FROM dual;"
        " DBMS_SESSION.SET_ROLE('X');"
    )
    assert binds == ["B__U", "B__I", "B__S"]
