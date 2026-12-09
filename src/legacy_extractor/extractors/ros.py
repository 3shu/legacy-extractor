"""Lector del almacén binario de Oracle Forms (cabecera "ROS.60050"): .fmb, .mmb, .olb y .pll.

Formato deducido por ingeniería inversa en el paso 7 (context.md §5), comparando binarios con su XML
de frmf2xml: 6 formularios de AWS (Forms 10.1.2 y 12.2.1.4) y los sintéticos SINT_*/SONDA_FORM creados
con frmxml2f 12.2.1.4. Todo lo no verificado ahí es SUPUESTO.

- Páginas de 4 KB. Una página válida empieza con su propio desplazamiento (u32, big-endian); el byte 12
  es el tipo: 0x72 = tablas/código, 0x6c = almacén de objetos. En páginas 0x72, el u16 del byte 8 es la
  longitud en uso: lo que sigue es basura de guardados anteriores (contiene restos de OTROS módulos).
- Registro de código (trigger, unidad de programa, código de menú): marca b"$ " o b'$"', u32, u16 y luego
  trozos con longitud u32: nombre, [BEGIN\\n, texto, \\nEND;, "TRIGGER (ÁMBITO)"] para triggers o [texto]
  para unidades. El texto es exacto (sin el BEGIN/END que agrega Forms). El índice del registro (primer
  campo de la fila) coincide con la propiedad 0x1d0 del objeto dueño. El ámbito del marcador no sirve:
  en ítems copiados queda "INTRNL.INTRNL".
- Almacén de objetos: flujo continuo de páginas 0x6c consecutivas (sin su cabecera de 16 bytes) que
  empieza con el registro 1 (el módulo); en módulos pequeños (.olb) va dentro de una página 0x72.
  Dirección lógica = 0x10000 + desplazamiento en el flujo. Registro: u32 (puntero), u32 secuencia
  (1, 2, 3...), u16 tipo, u32 padre, u16 n, n × (u16 propiedad, u32 valor). Un valor que cae dentro del
  flujo es un puntero: a otro registro o a una cadena terminada en NUL.
- Versión de Forms que guardó el archivo: u32 seis bytes antes de "Copyright (c)" en la cabecera del
  módulo (0x0745BB20 = 122010400 = 12.2.1.4.0).

Solo biblioteca estándar. No lanza excepciones por datos raros: deja avisos.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

PAGINA = 0x1000
MAGIA = b"ROS.60050"
TIPOS_MODULO = (0x16, 0x26, 0x11)  # FormModule, MenuModule, ObjectLibrary
_MARCA = re.compile(rb"\x24[\x20-\x27]")
_U32, _U16 = struct.Struct(">I"), struct.Struct(">H")


@dataclass
class RegistroCodigo:
    indice: int | None  # = propiedad 0x1d0 del objeto dueño (trigger, unidad, ítem de menú, módulo)
    nombre: bytes
    texto: bytes
    marcador: bytes | None  # "WHEN-BUTTON-PRESSED (BLOQUE.ITEM)" en triggers
    desplazamiento: int  # en el archivo, o dentro de las páginas concatenadas si es un registro grande


@dataclass
class Registro:
    dir: int
    seq: int
    tipo: int
    padre: int
    props: list[tuple[int, int]]

    def valor(self, prop: int) -> int | None:
        return next((v for p, v in self.props if p == prop), None)


@dataclass
class Ros:
    datos: bytes
    version: int | None = None
    registros: dict[int, Registro] = field(default_factory=dict)
    codigo: list[RegistroCodigo] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    _flujo: bytes = b""

    def cadena(self, ptr: int | None) -> bytes | None:
        """Cadena terminada en NUL en la dirección lógica `ptr` (None si no apunta al flujo)."""
        x = None if ptr is None else ptr - 0x10000
        if x is None or not 0 <= x < len(self._flujo) or ptr in self.registros:
            return None
        fin = self._flujo.find(b"\0", x)
        return self._flujo[x : len(self._flujo) if fin < 0 else fin]

    def es_puntero(self, v: int) -> bool:
        return 0 <= v - 0x10000 < len(self._flujo)


def _u32(d: bytes, i: int) -> int | None:
    return _U32.unpack_from(d, i)[0] if 0 <= i and i + 4 <= len(d) else None


def _paginas(d: bytes, tipo: int) -> list[int]:
    # Las páginas 0x72 de directorio (la de 0x1000 en .fmb) traen en el byte 4 la siguiente; las demás 0xffffffff.
    return [o for o in range(PAGINA, len(d) - 15, PAGINA)
            if _u32(d, o) == o and d[o + 12] == tipo and (tipo != 0x72 or _u32(d, o + 4) == 0xFFFFFFFF)]


def _fin_vivo(d: bytes, o: int) -> int:
    """Fin de la parte en uso de una página 0x72 (lo demás es basura de guardados anteriores)."""
    return min(o + _U16.unpack_from(d, o + 8)[0], len(d))


def _trozo(d: bytes, p: int, limite: int) -> tuple[bytes, int] | None:
    """Trozo con longitud u32 en p -> (bytes, posición siguiente); None si se sale del límite."""
    largo = _u32(d, p)
    if largo is None or p + 4 + largo > limite:
        return None
    return d[p + 4 : p + 4 + largo], p + 4 + largo


def _registro_codigo(d: bytes, k: int, limite: int) -> tuple[bytes, bytes, bytes | None] | None:
    """(nombre, texto, marcador) del registro de código cuya marca está en k; None si no cuadra.

    12.2.1.4: nombre, [BEGIN\\n, texto, \\nEND;, marcador] o [texto]. 10.1.2: sin marcador, y en unidades
    un trozo vacío entre el nombre y el texto.
    """
    r = _trozo(d, k + 8, limite)
    if r is None or not 0 < len(r[0]) < 256 or b"\0" in r[0]:
        return None
    nombre, p = r
    r = _trozo(d, p, limite)
    if r is not None and not r[0]:
        r = _trozo(d, r[1], limite)
    if r is None:
        return None
    if r[0] != b"BEGIN\n":
        return nombre, r[0], None
    texto = _trozo(d, r[1], limite)
    fin = texto and _trozo(d, texto[1], limite)
    if not fin or fin[0] != b"\nEND;":
        return None
    marcador = _trozo(d, fin[1], limite)
    if marcador and not (0 < len(marcador[0]) < 256 and re.fullmatch(rb"[ -~]+", marcador[0])):
        marcador = None
    return nombre, texto[0], marcador[0] if marcador else None


def _indice(d: bytes, k: int) -> int | None:
    """Índice del registro de código con marca en k.

    La fila empieza con 0xffffffff, u16, u16 y descriptores de campo (tipo, desplazamiento desde el byte 6).
    El primero es el índice: tipo 0x30 = 1 byte (visto); 0x38 = 2 bytes (SUPUESTO: más de 255 objetos).
    """
    s = d.rfind(b"\xff\xff\xff\xff", max(0, k - 160), k)
    if s < 0 or s + 10 > k:
        return None
    t, off = d[s + 8], d[s + 9]
    if t == 0x30:
        return d[s + 6 + off]
    return _U16.unpack_from(d, s + 6 + off)[0] if t == 0x38 else None


# Fila que ubica un registro de código grande en páginas 0x6c propias (fuera del flujo de objetos):
# descriptores fijos, índice (1 byte), u16 longitud, número de páginas, bytes de la lista, 0x0000 y las
# páginas (u32). Vista con 1 página (ORDERS, G1) y 2 (QAFE_FORM2, 11.1.2), en 10.1.2, 11.1.2 y 12.2.1.4.
_FILA_GRANDE = re.compile(rb"\xff\xff\xff\xff\x00.\x05\x05\x30\x0e\x38\x10\x30\x12\x30\x13\xa8\x16", re.DOTALL)


def _grandes(d: bytes, vivas: list[tuple[int, int]]) -> list[tuple[int, list[int]]]:
    """[(índice, páginas)] de los registros de código grandes."""
    salida = []
    for o, vivo in vivas:
        for m in _FILA_GRANDE.finditer(d, o + 16, min(vivo + 32, o + PAGINA)):  # la fila puede pasar del "en uso"
            s = m.start()
            if s >= vivo:
                break
            n, ancho = d[s + 24], d[s + 25]
            paginas = [_u32(d, s + 28 + 4 * i) for i in range(n)]
            if n and ancho == 4 * n and all(p is not None and p % PAGINA == 0 and _u32(d, p) == p for p in paginas):
                salida.append((d[s + 20], paginas))
    return salida


def _leer_codigo(d: bytes, ros: Ros) -> None:
    vivas = [(o, _fin_vivo(d, o)) for o in _paginas(d, 0x72)]
    # (búfer, inicio, fin de la búsqueda, límite de los trozos, índice fijo) por zona.
    zonas = [(d, o + 16, vivo, o + PAGINA, None) for o, vivo in vivas]
    for indice, paginas in _grandes(d, vivas):
        datos = b"".join(d[p + 16 : p + PAGINA] for p in paginas)
        zonas.append((datos, 0, 64, len(datos), indice))  # la fila empieza al principio de la primera página
    for buf, ini, fin, limite, fijo in zonas:
        for m in _MARCA.finditer(buf, ini, min(fin, len(buf))):
            k = m.start()
            r = _registro_codigo(buf, k, limite)  # los trozos pueden pasar del "en uso", no de la página
            if r is None:
                if 0 < (_u32(buf, k + 8) or 0) < 256:
                    ros.avisos.append(f"registro de código ilegible (¿cruza el límite de página?): {buf[k + 12 : k + 40]!r}")
                continue
            nombre, texto, marcador = r
            ros.codigo.append(RegistroCodigo(_indice(buf, k) if fijo is None else fijo, nombre, texto, marcador, k))
            if fijo is not None:
                break


def _registros(flujo: bytes) -> dict[int, Registro]:
    salida: dict[int, Registro] = {}
    p, seq = 0, 1
    while True:
        patron = _U32.pack(seq)
        q = flujo.find(patron, p)
        while q != -1 and not (q >= 4 and q + 12 <= len(flujo) and _U16.unpack_from(flujo, q + 4)[0] < 0x400
                               and _U16.unpack_from(flujo, q + 10)[0] < 400):
            q = flujo.find(patron, q + 1)
        if q == -1:
            return salida
        tipo, padre, n = struct.unpack_from(">HIH", flujo, q + 4)
        if q + 12 + 6 * n > len(flujo):
            return salida
        props = [struct.unpack_from(">HI", flujo, q + 12 + 6 * i) for i in range(n)]
        salida[0x10000 + q - 4] = Registro(0x10000 + q - 4, seq, tipo, padre, props)
        p, seq = q + 12 + 6 * n, seq + 1


def _flujo_objetos(d: bytes) -> bytes:
    """Flujo del almacén de objetos.

    Páginas 0x6c consecutivas desde la que trae el registro 1 (el módulo). SUPUESTO: en módulos grandes el
    flujo sigue siendo contiguo (visto hasta 8 páginas); si no, faltarán registros y se avisa.
    """
    for o in _paginas(d, 0x6c):
        if _u32(d, o + 20) == 1 and _U16.unpack_from(d, o + 24)[0] in TIPOS_MODULO:
            paginas = []
            while _u32(d, o) == o and o + 16 <= len(d) and d[o + 12] == 0x6c:
                paginas.append(o)
                o += PAGINA
            return b"".join(d[p + 16 : p + PAGINA] for p in paginas)
    # Módulo pequeño: el almacén va dentro de una página 0x72 (visto en .olb).
    for o in _paginas(d, 0x72):
        for m in re.finditer(rb"\x00\x00\x00\x01\x00[\x16\x26\x11]\x00\x00\x00\x00", d[o + 16 : _fin_vivo(d, o)]):
            q = o + 16 + m.start()
            return d[q - 4 : o + PAGINA]
    return b""


def _version(d: bytes) -> int | None:
    vivos = [(o + 16, _fin_vivo(d, o)) for o in _paginas(d, 0x72)]
    for m in re.finditer(rb"Copyright \(c\)", d):
        i = m.start()
        if any(a <= i < b for a, b in vivos) and d[i - 2] == 0:
            return _u32(d, i - 6)
    return None


def leer(datos: bytes) -> Ros:
    if not datos.startswith(MAGIA):
        raise ValueError(f"no es un binario de Forms reconocido (cabecera {datos[:10]!r}, se esperaba {MAGIA!r})")
    ros = Ros(datos=datos, version=_version(datos))
    ros._flujo = _flujo_objetos(datos)
    _leer_codigo(datos, ros)
    ros.registros = _registros(ros._flujo) if ros._flujo else {}
    return ros
