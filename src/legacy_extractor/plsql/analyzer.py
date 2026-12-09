"""Analizador PL/SQL de Forms: recorre los tokens y produce `Hallazgo`s deterministas.

Detecta:
- Referencias `:GLOBAL.X`, `:SYSTEM.X`, `:PARAMETER.X` y `:BLOQUE.ITEM`, con acceso
  (escritura si van seguidas de `:=` o están en la lista INTO; sin acceso conocido si son
  argumento de una rutina no built-in, que podría declararlas OUT; lectura en otro caso).
- Referencias indirectas en NAME_IN / COPY / DEFAULT_VALUE / ERASE con nombre literal.
- Llamadas a built-ins del catálogo `data/builtins.yaml` (categoría y riesgo del catálogo),
  con argumentos literales; SET_*/GET_*_PROPERTY con propiedad y valor; CALL_FORM,
  OPEN_FORM y NEW_FORM con el nombre de formulario normalizado en `valor`.
- Sentencias SQL (SELECT/INSERT/UPDATE/DELETE/MERGE) con la primera tabla en `valor`;
  COMMIT/ROLLBACK/SAVEPOINT; EXECUTE IMMEDIATE y OPEN ... FOR dinámico; FOR UPDATE y
  LOCK TABLE; RAISE y WHEN OTHERS.
- Variables de paquete (estado por sesión) en la parte declarativa de especificaciones y
  cuerpos de paquete: categoría `estado_paquete`, riesgo alto.
- Llamadas a rutinas que no están en el catálogo: `llamada` si el nombre está calificado
  (paquete.rutina) o es una unidad de programa conocida del módulo; `desconocido` si no.

ponytail: análisis por tokens, sin árbol sintáctico. Techo conocido: la tabla de una
consulta es solo la primera después de FROM/INTO/UPDATE (no lista joins), y los
argumentos OUT de rutinas externas no se distinguen. Subir a un parser si el paso 8 lo
necesita.
"""

from __future__ import annotations

import re
from fnmatch import fnmatchcase
from functools import cache
from importlib import resources

import yaml

from ..model import Hallazgo
from .lexer import Token, significativos
from .unidades import variables_paquete

# Palabras reservadas / estructurales: nunca son llamadas a rutinas.
PALABRAS_CLAVE = frozenset(
    """
    ALL AND ANY AS ASC BEGIN BETWEEN BODY BY CASE CLOSE COMMIT CONSTANT CURSOR DECLARE
    DEFAULT DELETE DESC DISTINCT ELSE ELSIF END EXCEPTION EXIT FETCH FOR FROM FUNCTION
    GOTO GROUP HAVING IF IMMEDIATE IN INSERT INTO IS LIKE LOCK LOOP MERGE NOT NULL OF
    ON OPEN OR ORDER OTHERS OUT PACKAGE PRAGMA PRIOR PROCEDURE RAISE RECORD RETURN
    REVERSE ROLLBACK ROWTYPE SAVEPOINT SELECT SET SUBTYPE TABLE THEN TYPE UNION UPDATE
    USING VALUES WHEN WHERE WHILE WITH EXECUTE TRUE FALSE ROWNUM ROWID LEVEL CONNECT
    START NOCOPY BULK COLLECT LIMIT FORALL INDEX MINUS INTERSECT JOIN LEFT RIGHT INNER
    OUTER FULL CROSS NOWAIT WAIT SKIP LOCKED MODE SHARE EXCLUSIVE ROW CONTINUE
    """.split()
)
# Tokens tras los que empieza una sentencia.
_INICIO_SENTENCIA = frozenset({";", "BEGIN", "THEN", "ELSE", "LOOP", "DECLARE", "EXCEPTION", "IS", "AS", "(", ">>"})
# Palabras tras las que un nombre es una declaración, no una llamada.
_DECLARA = frozenset({"PROCEDURE", "FUNCTION", "CURSOR", "PACKAGE", "BODY", "TYPE", "SUBTYPE", "END"})
# Palabras tras las que un nombre es una tabla (INSERT INTO t (cols) no es una llamada).
_TABLA_PREVIA = frozenset({"INTO", "FROM", "UPDATE", "JOIN"})
_NAVEGA_FORM = frozenset({"CALL_FORM", "OPEN_FORM", "NEW_FORM"})
# Referencias indirectas: built-in -> (índice del argumento con el nombre, acceso).
_INDIRECTAS = {"NAME_IN": (0, "lectura"), "COPY": (1, "escritura"), "DEFAULT_VALUE": (1, "escritura"), "ERASE": (0, "escritura")}
_PREFIJOS_BIND = {"GLOBAL": "variable_global", "SYSTEM": "variable_system", "PARAMETER": "parametro"}
# Built-ins que se usan como expresión sin paréntesis (IF FORM_SUCCESS THEN ...). El resto
# solo cuenta si se invoca: un nombre corto como POST o MESSAGE puede ser una columna.
_SIN_ARGUMENTOS = frozenset(
    "FORM_SUCCESS FORM_FAILURE FORM_FATAL ERROR_CODE ERROR_TEXT ERROR_TYPE DBMS_ERROR_CODE "
    "DBMS_ERROR_TEXT MESSAGE_CODE MESSAGE_TEXT MESSAGE_TYPE USER UID".split()
)
_NOMBRE_ITEM = re.compile(r"^[^\W\d][\w$#]*(\.[^\W\d][\w$#]*)?$")


@cache
def catalogo() -> tuple[dict[str, dict], list[tuple[str, dict]], frozenset[str]]:
    """(nombres exactos, patrones en orden, nombres a ignorar) de data/builtins.yaml."""
    datos = yaml.safe_load(resources.files("legacy_extractor").joinpath("data/builtins.yaml").read_text(encoding="utf-8"))
    exactos, patrones = {}, []
    for clave, info in datos["builtins"].items():
        if any(c in clave for c in "*?["):
            patrones.append((clave, info))
        else:
            exactos[clave] = info
    return exactos, patrones, frozenset(datos.get("ignorar", []))


def buscar_builtin(nombre: str) -> dict | None:
    exactos, patrones, _ = catalogo()
    if nombre in exactos:
        return exactos[nombre]
    return next((info for patron, info in patrones if fnmatchcase(nombre, patron)), None)


def nombre_formulario(ruta: str) -> str:
    """'D:\\dp_project\\X.fmx' -> 'X' (sin carpeta ni extensión, en mayúsculas)."""
    base = re.split(r"[\\/]", ruta.strip())[-1]
    return re.sub(r"\.(fmx|fmb)$", "", base, flags=re.IGNORECASE).upper()


def _sup(t: Token | None) -> str | None:
    return t.texto.upper() if t is not None and t.tipo in ("ident", "op") else None


class _Analisis:
    def __init__(self, texto: str, rutinas_locales: frozenset[str]):
        self.toks = significativos(texto)
        # Las rutinas declaradas dentro del propio bloque también son locales.
        anidadas = {
            self.toks[k + 1].texto.upper()
            for k in range(len(self.toks) - 1)
            if _sup(self.toks[k]) in ("PROCEDURE", "FUNCTION") and self.toks[k + 1].tipo == "ident"
        }
        self.locales = rutinas_locales | anidadas
        self.hallazgos: list[Hallazgo] = []
        # Pila de paréntesis abiertos: nombre de la rutina invocada o None.
        self.parentesis: list[str | None] = []
        _, _, self.ignorar = catalogo()

    def tok(self, i: int) -> Token | None:
        return self.toks[i] if 0 <= i < len(self.toks) else None

    def agregar(self, t: Token, categoria: str, simbolo: str, **extra) -> None:
        self.hallazgos.append(Hallazgo(categoria=categoria, simbolo=simbolo, linea=t.linea, columna=t.columna, **extra))

    # ------------------------------------------------------------------ utilidades
    def cadena_nombre(self, i: int) -> tuple[str, int]:
        """IDENT(.IDENT)* desde i -> (nombre en mayúsculas, índice siguiente)."""
        partes = [self.toks[i].texto.upper()]
        j = i + 1
        while _sup(self.tok(j)) == "." and self.tok(j + 1) is not None and self.tok(j + 1).tipo == "ident":
            partes.append(self.toks[j + 1].texto.upper())
            j += 2
        return ".".join(partes), j

    def argumentos(self, i: int) -> tuple[list[list[Token]], int]:
        """Argumentos de la llamada cuyo '(' está en i -> (lista de tokens por argumento, índice tras ')')."""
        args, actual, nivel, j = [], [], 0, i + 1
        while j < len(self.toks):
            s = _sup(self.toks[j])
            if s == "(":
                nivel += 1
            elif s == ")":
                if nivel == 0:
                    if actual or args:
                        args.append(actual)
                    return args, j + 1
                nivel -= 1
            elif s == "," and nivel == 0:
                args.append(actual)
                actual = []
                j += 1
                continue
            actual.append(self.toks[j])
            j += 1
        if actual or args:
            args.append(actual)
        return args, j

    @staticmethod
    def literal(arg: list[Token]) -> str | None:
        if len(arg) == 1 and arg[0].tipo == "cadena":
            return arg[0].valor
        if len(arg) == 1 and arg[0].tipo == "numero":
            return arg[0].texto
        if len(arg) == 2 and arg[0].texto == "-" and arg[1].tipo == "numero":
            return "-" + arg[1].texto
        return None

    @staticmethod
    def texto_arg(arg: list[Token]) -> str:
        return " ".join(t.texto for t in arg)

    def en_lista_into(self, i: int) -> bool:
        j = i - 1
        while (t := self.tok(j)) is not None and (t.tipo == "bind" or t.texto == ","):
            j -= 1
        return _sup(self.tok(j)) == "INTO"

    def inicio_sentencia(self, i: int) -> bool:
        anterior = self.tok(i - 1)
        return anterior is None or _sup(anterior) in _INICIO_SENTENCIA

    # ------------------------------------------------------------------ reglas
    def bind(self, i: int) -> None:
        t = self.toks[i]
        simbolo = t.texto.upper()
        prefijo = simbolo[1:].split(".")[0]
        categoria = _PREFIJOS_BIND.get(prefijo, "referencia_item")
        if _sup(self.tok(i + 1)) == ":=" or self.en_lista_into(i):
            acceso = "escritura"
        elif (rutina := self.parentesis[-1] if self.parentesis else None) and rutina not in self.ignorar and buscar_builtin(rutina) is None:
            acceso = None  # argumento de una rutina externa: podría ser OUT
        else:
            acceso = "lectura"
        self.agregar(t, categoria, simbolo, acceso=acceso)

    def sql(self, i: int, palabra: str) -> None:
        """SELECT/INSERT/UPDATE/DELETE/MERGE: primera tabla tras FROM/INTO/UPDATE."""
        objetivo = {"SELECT": "FROM", "DELETE": "FROM", "INSERT": "INTO", "MERGE": "INTO"}.get(palabra)
        tabla, nivel, j = None, 0, i + 1
        if palabra == "UPDATE":
            j = i  # la tabla va justo después de UPDATE
        while (t := self.tok(j)) is not None and t.texto != ";":
            s = _sup(t)
            if s == "(":
                nivel += 1
            elif s == ")":
                if nivel == 0:
                    break
                nivel -= 1
            elif nivel == 0 and (s == objetivo or (palabra == "UPDATE" and j == i)):
                siguiente = self.tok(j + 1)
                if siguiente is not None and siguiente.tipo in ("ident", "qident"):
                    tabla = self.cadena_nombre(j + 1)[0] if siguiente.tipo == "ident" else siguiente.texto
                break
            j += 1
        self.agregar(self.toks[i], "consulta", palabra, valor=tabla)

    def palabra_clave(self, i: int, palabra: str) -> None:
        t, siguiente = self.toks[i], _sup(self.tok(i + 1))
        if palabra in ("SELECT", "INSERT", "UPDATE", "DELETE", "MERGE") and self.inicio_sentencia(i):
            self.sql(i, palabra)
        elif palabra in ("COMMIT", "ROLLBACK", "SAVEPOINT") and self.inicio_sentencia(i):
            self.agregar(t, "transaccion", palabra)
        elif palabra == "EXECUTE" and siguiente == "IMMEDIATE":
            sig = self.tok(i + 2)
            valor = sig.valor if sig is not None and sig.tipo == "cadena" else None
            self.agregar(t, "sql_dinamico", "EXECUTE IMMEDIATE", valor=valor, riesgo="alto" if valor is None else "medio")
        elif palabra == "OPEN" and (j := self._for_de_open(i)) is not None and _sup(self.tok(j + 1)) != "SELECT":
            self.agregar(t, "sql_dinamico", "OPEN FOR", riesgo="alto")
        elif palabra == "FOR" and siguiente == "UPDATE":
            self.agregar(t, "bloqueo", "FOR UPDATE", riesgo="medio")
        elif palabra == "LOCK" and siguiente == "TABLE":
            self.agregar(t, "bloqueo", "LOCK TABLE", riesgo="alto")
        elif palabra == "RAISE":
            sig = self.tok(i + 1)
            valor = self.cadena_nombre(i + 1)[0] if sig is not None and sig.tipo == "ident" else None
            self.agregar(t, "control_errores", "RAISE", valor=valor)
        elif palabra == "WHEN" and siguiente == "OTHERS":
            self.agregar(t, "control_errores", "WHEN OTHERS")

    def _for_de_open(self, i: int) -> int | None:
        """OPEN cursor FOR ...: índice del FOR, o None si es un OPEN normal."""
        if self.tok(i + 1) is None or self.tok(i + 1).tipo not in ("ident", "bind"):
            return None
        return i + 2 if _sup(self.tok(i + 2)) == "FOR" else None

    def llamada(self, i: int, nombre: str, j: int) -> None:
        """Nombre (calificado) en i; j = índice tras el nombre."""
        t = self.toks[i]
        anterior = _sup(self.tok(i - 1))
        if anterior in _DECLARA or anterior in _TABLA_PREVIA:
            return
        if nombre.endswith((".NEXTVAL", ".CURRVAL")):
            self.agregar(t, "consulta", "SECUENCIA", valor=nombre.rsplit(".", 1)[0])
            return
        info = buscar_builtin(nombre)
        tiene_args = _sup(self.tok(j)) == "("
        en_sentencia = _sup(self.tok(j)) == ";" and self.inicio_sentencia(i)
        args: list[list[Token]] = []
        if tiene_args:
            args, _ = self.argumentos(j)
        if info is not None and not (tiene_args or en_sentencia or nombre in _SIN_ARGUMENTOS):
            return  # mención sin invocación (p. ej. una columna con nombre de built-in)
        if info is not None:
            extra: dict = {"argumentos": [self.literal(a) for a in args]}
            if info.get("riesgo"):
                extra["riesgo"] = info["riesgo"]
            if fnmatchcase(nombre, "SET_*_PROPERTY") and len(args) >= 2:
                extra["propiedad"] = self.texto_arg(args[-2]).upper()
                extra["valor"] = self.texto_arg(args[-1])
            elif fnmatchcase(nombre, "GET_*_PROPERTY") and args:
                extra["propiedad"] = self.texto_arg(args[-1]).upper()
            elif nombre in _NAVEGA_FORM and args and (destino := self.literal(args[0])):
                extra["valor"] = nombre_formulario(destino)
            self.agregar(t, info["categoria"], nombre, **extra)
            if nombre in _INDIRECTAS:
                self.indirecta(t, nombre, args)
            return
        # No es built-in: ¿es una llamada?
        if nombre.split(".")[0] in PALABRAS_CLAVE or nombre in self.ignorar:
            return
        if tiene_args:
            _, tras = self.argumentos(j)
            if _sup(self.tok(tras)) == ":=":  # asignación a un elemento de colección
                return
        elif not en_sentencia:
            return
        categoria = "llamada" if "." in nombre or nombre in self.locales else "desconocido"
        self.agregar(t, categoria, nombre, argumentos=[self.literal(a) for a in args])

    def indirecta(self, t: Token, nombre: str, args: list[list[Token]]) -> None:
        indice, acceso = _INDIRECTAS[nombre]
        if indice >= len(args) or (ref := self.literal(args[indice])) is None:
            return
        ref = ref.strip().upper()
        if not _NOMBRE_ITEM.match(ref):
            return
        categoria = _PREFIJOS_BIND.get(ref.split(".")[0], "referencia_item")
        self.agregar(t, categoria, ":" + ref, acceso=acceso, valor=nombre)

    # ------------------------------------------------------------------ recorrido
    def ejecutar(self) -> list[Hallazgo]:
        i = 0
        while i < len(self.toks):
            t = self.toks[i]
            s = _sup(t)
            if t.tipo == "bind":
                self.bind(i)
            elif s == "(":
                previo = self.tok(i - 1)
                es_llamada = previo is not None and previo.tipo == "ident" and previo.texto.upper() not in PALABRAS_CLAVE
                self.parentesis.append(self._nombre_hacia_atras(i - 1) if es_llamada else None)
            elif s == ")":
                if self.parentesis:
                    self.parentesis.pop()
            elif t.tipo == "ident" and _sup(self.tok(i - 1)) != "." and _sup(self.tok(i - 1)) != "%":
                palabra = t.texto.upper()
                if palabra in PALABRAS_CLAVE and _sup(self.tok(i + 1)) != ".":
                    self.palabra_clave(i, palabra)
                else:
                    nombre, j = self.cadena_nombre(i)
                    if _sup(self.tok(j)) != ":=":
                        self.llamada(i, nombre, j)
                    i = j
                    continue
            i += 1
        return self.hallazgos

    def _nombre_hacia_atras(self, i: int) -> str:
        partes = [self.toks[i].texto.upper()]
        while _sup(self.tok(i - 1)) == "." and self.tok(i - 2) is not None and self.tok(i - 2).tipo == "ident":
            partes.insert(0, self.toks[i - 2].texto.upper())
            i -= 2
        return ".".join(partes)


def analizar(texto: str, rutinas_locales: frozenset[str] = frozenset()) -> list[Hallazgo]:
    """Hallazgos del bloque de código, en orden de aparición.

    `rutinas_locales`: nombres (en mayúsculas) de unidades de programa del mismo módulo;
    sus llamadas se informan como `llamada` en vez de `desconocido`.
    """
    a = _Analisis(texto, rutinas_locales)
    hallazgos = a.ejecutar()
    for t in variables_paquete(a.toks):
        hallazgos.append(Hallazgo(categoria="estado_paquete", simbolo=t.texto.upper(), linea=t.linea, columna=t.columna, riesgo="alto"))
    return sorted(hallazgos, key=lambda h: (h.linea, h.columna))  # orden estable: aparición
