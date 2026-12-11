"""Biblioteca común del modo sombra (destinos React y APEX).

Cada `sombra_<form>.py` declara escenarios; esta biblioteca ejecuta el camino legado (PL/SQL/DML por
python-oracledb), el moderno (API HTTP con sesión) y escribe `RESULTADOS_SOMBRA_<NOMBRE>.md`.
Código de salida del script = número de diferencias. Solo se ejecuta contra `lx-oracle`.

    s = Sombra("ORDERS", Path(__file__).parent)

    @s.caso("S1 total")
    def _():
        legado = s.plsql("BEGIN :t := pkg.total(:id); END;", {"t": oracledb.NUMBER, "id": 1})["t"]
        estado, cuerpo = s.api("GET", "/api/orders/1")
        s.comparar("S1 total", legado, cuerpo["total"], iguales_dinero)

    sys.exit(s.informe())

Un caso se ejecuta al decorarlo. Si lanza, cuenta como diferencia (nunca "0 diferencias" por no haber
comparado); si lanza `NoCubre`, va a la lista "no cubre" (se comprueba en el navegador).
"""

from __future__ import annotations

import json
import operator
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import oracledb

from legacy_extractor.plsql.analyzer import buscar_builtin
from legacy_extractor.plsql.lexer import significativos, tokenizar

RAIZ = Path(__file__).resolve().parents[1]
_VARIABLES_FORMS = (":GLOBAL.", ":SYSTEM.", ":PARAMETER.")
# El catálogo lo trata como excepción predefinida (data/builtins.yaml, ignorar), pero solo existe en Forms.
_SOLO_FORMS = {"FORM_TRIGGER_FAILURE"}
# El catálogo los lista (sesion_bd, control_errores) por su riesgo en la migración, pero son de la BD: en el camino
# legado se evalúan como el usuario de sesión, igual que en Forms.
_DE_LA_BD = {"USER", "UID", "SYS_CONTEXT", "RAISE_APPLICATION_ERROR"}


class NoCubre(Exception):
    """El código depende de Forms (built-in o variable de sistema): la sombra no lo ejecuta."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


def bind_items(codigo: str) -> tuple[str, list[str]]:
    """`:BLOQUE.ITEM` -> `:BLOQUE__ITEM` (único cambio mecánico permitido en el camino legado).

    Devuelve el código y los nombres de bind en orden de aparición, sin duplicados. No toca cadenas ni
    comentarios (recorre los tokens del lexer). Lanza NoCubre ante :GLOBAL/:SYSTEM/:PARAMETER o built-ins.
    """
    toks = significativos(codigo)
    for i, t in enumerate(toks):
        if t.tipo != "ident" or (i and toks[i - 1].texto == "."):
            continue
        nombre = t.texto.upper()
        if nombre in _DE_LA_BD or nombre.startswith("DBMS_"):
            continue
        if i + 2 < len(toks) and toks[i + 1].texto == "." and toks[i + 2].tipo == "ident":
            calificado = f"{nombre}.{toks[i + 2].texto.upper()}"
            if buscar_builtin(calificado):
                raise NoCubre(f"built-in {calificado}")
        if nombre in _SOLO_FORMS or buscar_builtin(nombre):
            raise NoCubre(f"built-in {nombre}")

    partes, binds = [], []
    for t in tokenizar(codigo):
        texto = t.texto
        if t.tipo == "bind":
            if texto.upper().startswith(_VARIABLES_FORMS):
                raise NoCubre(f"variable {texto}")
            texto = texto.replace(".", "__")
            if texto[1:] not in binds:
                binds.append(texto[1:])
        partes.append(texto)
    return "".join(partes), binds


def iguales_dinero(a, b, tol: float = 0.005) -> bool:
    if a is None or b is None:
        return a is b
    return abs(float(a) - float(b)) < tol


@dataclass
class Resultado:
    caso: str
    legado: str
    moderno: str
    coincide: bool


def cargar_env(ruta: Path = RAIZ / ".env") -> None:
    """KEY=valor de .env sin pisar variables ya definidas."""
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip().strip("'\""))


def _es_tipo(valor) -> bool:
    return isinstance(valor, (oracledb.ApiType, oracledb.DbType)) or valor in (int, float, str)


class Sombra:
    def __init__(self, nombre: str, salida: Path):
        cargar_env()
        self.nombre = nombre.upper()
        self.salida = Path(salida)
        self.resultados: list[Resultado] = []
        self.no_cubre: list[tuple[str, str]] = []
        self._conexion = None
        self._cookie: str | None = None
        self.api_url = os.environ.get("LX_SOMBRA_API", "http://localhost:3100").rstrip("/")

    # ---------------------------------------------------------------- camino legado
    def _bd(self):
        if self._conexion is None:
            self._conexion = oracledb.connect(
                user=os.environ["LX_SOMBRA_USUARIO"],
                password=os.environ["LX_SOMBRA_CONTRASENA"],
                dsn=os.environ.get("LX_SOMBRA_DSN", "localhost:1522/FREEPDB1"),
            )
            self._conexion.autocommit = True  # como el COMMIT de Forms: la API debe ver el estado
        return self._conexion

    def plsql(self, bloque: str, binds: dict | None = None) -> dict:
        """Ejecuta el bloque; los binds cuyo valor es un tipo (oracledb.NUMBER, STRING...) son OUT y se devuelven."""
        with self._bd().cursor() as cur:
            valores = {k: cur.var(v) if _es_tipo(v) else v for k, v in (binds or {}).items()}
            cur.execute(bloque, valores)
            return {k: v.getvalue() for k, v in valores.items() if _es_tipo((binds or {})[k])}

    def codigo_error(self, bloque: str, binds: dict | None = None) -> int | None:
        """Número ORA del error, o None si el bloque no falla."""
        try:
            self.plsql(bloque, binds)
        except oracledb.DatabaseError as e:
            return e.args[0].code
        return None

    def consulta(self, sql: str, binds: dict | None = None) -> list[dict]:
        """Filas como dicts con los nombres de columna en minúsculas."""
        with self._bd().cursor() as cur:
            cur.execute(sql, binds or {})
            columnas = [d[0].lower() for d in cur.description]
            return [dict(zip(columnas, fila)) for fila in cur.fetchall()]

    # ---------------------------------------------------------------- camino moderno
    def _http(self, metodo: str, ruta: str, cuerpo=None) -> tuple[int, object, object]:
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        peticion = urllib.request.Request(self.api_url + ruta, data=datos, method=metodo.upper())
        if datos is not None:
            peticion.add_header("Content-Type", "application/json")
        if self._cookie:
            peticion.add_header("Cookie", self._cookie)
        try:
            with urllib.request.urlopen(peticion, timeout=30) as r:
                estado, texto, cabeceras = r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:  # 4xx/5xx son respuestas, no fallos de la sombra
            estado, texto, cabeceras = e.code, e.read(), e.headers
        try:
            valor = json.loads(texto) if texto else None
        except ValueError:
            valor = texto.decode(errors="replace")
        return estado, valor, cabeceras

    def api(self, metodo: str, ruta: str, cuerpo: dict | None = None) -> tuple[int, object]:
        """Llama a la API como LX_SOMBRA_USUARIO; la primera vez inicia sesión y guarda la cookie."""
        if self._cookie is None:
            estado, valor, cabeceras = self._http(
                "POST",
                "/api/auth/login",
                {"usuario": os.environ["LX_SOMBRA_USUARIO"], "contrasena": os.environ["LX_SOMBRA_CONTRASENA"]},
            )
            cookie = next((c.split(";", 1)[0] for c in cabeceras.get_all("Set-Cookie") or [] if c.startswith("lx_sesion=")), None)
            if estado != 200 or not cookie:
                raise RuntimeError(f"login en la API falló: HTTP {estado} {valor}")
            self._cookie = cookie
        estado, valor, _ = self._http(metodo, ruta, cuerpo)
        return estado, valor

    # ---------------------------------------------------------------- registro e informe
    def comparar(self, caso: str, legado, moderno, igual=operator.eq) -> bool:
        try:
            coincide = bool(igual(legado, moderno))
        except Exception:  # comparar tipos incompatibles es una diferencia, no un fallo
            coincide = False
        self.resultados.append(Resultado(caso, repr(legado), repr(moderno), coincide))
        return coincide

    def caso(self, nombre: str):
        """Decorador: ejecuta el caso ya. Una excepción es una diferencia; NoCubre va aparte."""

        def ejecutar(funcion):
            try:
                funcion()
            except NoCubre as e:
                self.no_cubre.append((nombre, e.motivo))
            except Exception as e:
                self.resultados.append(Resultado(nombre, "-", f"ERROR: {type(e).__name__}: {e}", False))
            return funcion

        return ejecutar

    def informe(self) -> int:
        diferencias = sum(not r.coincide for r in self.resultados)

        def celda(texto: str) -> str:
            return texto.replace("|", "\\|").replace("\n", " ")[:200]

        lineas = [
            f"# Resultados de sombra — {self.nombre}",
            "",
            f"Comparaciones: {len(self.resultados)} · diferencias: {diferencias} · no cubre: {len(self.no_cubre)}",
            "",
            "| Caso | Legado | Moderno | Igual |",
            "|---|---|---|---|",
            *(f"| {celda(r.caso)} | {celda(r.legado)} | {celda(r.moderno)} | {'OK' if r.coincide else 'DIFF'} |" for r in self.resultados),
            "",
            "## No cubre (se comprueba en el navegador, PRUEBAS.md)",
            "",
            *(f"- {caso}: {motivo}" for caso, motivo in self.no_cubre),
            *([] if self.no_cubre else ["- (ninguno)"]),
            "",
        ]
        self.salida.mkdir(parents=True, exist_ok=True)
        (self.salida / f"RESULTADOS_SOMBRA_{self.nombre}.md").write_text("\n".join(lineas), encoding="utf-8")
        print(f"Sombra {self.nombre}: {len(self.resultados)} comparaciones, {diferencias} diferencias, {len(self.no_cubre)} no cubre")
        return diferencias
