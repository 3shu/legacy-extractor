"""Fase aprender (paso 12f): de lo resuelto a mano a patrones del catálogo.

Diseño: docs/superpowers/specs/2026-12-10-verificar-aprender-design.md §6–§7. La firma y el caso de prueba de un
candidato salen solo de la forma normalizada (`firma.forma`), que no conserva nombres, mensajes ni literales: nada
del cliente llega a `patrones/`.
"""

from __future__ import annotations

# token de la forma → (prefijo en la firma, sufijo de tipo, texto sintético con {n})
_HUECOS = {"ID": ("i", "", "v{n}"), ":B": ("b", ":bind", ":b{n}.c{n}"),
           "'S'": ("s", ":cadena", "'texto{n}'"), "N": ("n", ":numero", "{n}")}


def _recorrer(forma: str, hueco) -> list[str]:
    cuenta: dict[str, int] = {}
    salida = []
    for t in forma.split(" "):
        if t in _HUECOS:
            cuenta[t] = cuenta.get(t, 0) + 1
            salida.append(hueco(t, cuenta[t]))
        else:
            salida.append(t)
    return salida


def firma_desde_forma(forma: str) -> str:
    """Firma que reconoce exactamente esa forma: ID → {iN}, :B → {bN:bind}, 'S' → {sN:cadena}, N → {nN:numero}."""
    # ponytail: reconoce solo la forma vista; ampliarla (opcionales, listas) lo hace una persona antes de promover
    return " ".join(_recorrer(forma, lambda t, n: "{%s%d%s}" % (_HUECOS[t][0], n, _HUECOS[t][1])))


def entrada_sintetica(forma: str) -> str:
    """Código de prueba con esa forma (v1, :b1.c1, 'texto1', 1), una sentencia por línea."""
    texto = " ".join(_recorrer(forma, lambda t, n: _HUECOS[t][2].format(n=n)))
    return texto.replace(" ; ", " ;\n").rstrip() + "\n"
