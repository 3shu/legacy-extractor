"""Extractor de librerías .pld.

Fixtures en tests/fixtures/sinteticos/pld/: salida real de `frmcmp_batch script=YES`
(Forms 12.2.1.4) a partir de las fuentes escritas a mano en fuente/SINT_LIB*.pld.
"""

from pathlib import Path

import pytest

from legacy_extractor.extractors.pld import ExtractorPld

PLD = Path(__file__).parent / "fixtures" / "sinteticos" / "pld"


def _extraer(ruta: Path):
    (lib,) = ExtractorPld().extraer(ruta, ruta.name, "0" * 64)
    return lib


def test_libreria_sintetica():
    lib = _extraer(PLD / "SINT_LIB.pld")
    assert (lib.id, lib.confianza, lib.librerias_adjuntas, lib.no_extraido) == ("libreria:SINT_LIB", "alta", ["LIBA"], [])
    assert [(u.tipo, u.nombre, u.origen.linea, u.codigo.lineas) for u in lib.unidades_programa] == [
        ("procedimiento", "ABRIR", 4, 8),
        ("paquete_especificacion", "PKG_ESTADO", 14, 6),
        ("paquete_cuerpo", "PKG_ESTADO", 22, 41),  # anidada en columna 1, CASE, cadenas con END;, inicialización
    ]
    abrir, _, cuerpo = lib.unidades_programa
    hallazgos = {(h.categoria, h.simbolo) for h in abrir.codigo.hallazgos}
    assert {("navegacion", "CALL_FORM"), ("llamada", "PKG_UTIL.DOBLE"), ("alto_riesgo", "HOST")} <= hallazgos
    # Los subprogramas del paquete son llamadas locales, no `desconocido`.
    assert ("llamada", "INTERNA") in {(h.categoria, h.simbolo) for h in cuerpo.codigo.hallazgos}
    assert cuerpo.codigo.texto.endswith("END pkg_estado;")


def test_adjuntas_sin_ruta_y_en_orden_del_archivo():
    lib = _extraer(PLD / "SINT_LIB2.pld")
    assert lib.librerias_adjuntas == ["SINT_LIB", "LIBA"]
    assert [(u.tipo, u.nombre) for u in lib.unidades_programa] == [("funcion", "SUMA")]


def test_forma_de_entrada_y_casos_borde(tmp_path):
    f = tmp_path / "x.pld"
    f.write_bytes(
        ".ATTACH LIB C:\\libs\\Comun.pll START\n.otra cosa\n"
        "PROCEDURE decl_sola;\nbasura;\nFUNCTION f RETURN NUMBER IS BEGIN RETURN 'é'; ".encode("cp1252")
    )
    lib = _extraer(f)
    assert (lib.nombre, lib.librerias_adjuntas, lib.confianza) == ("X", ["COMUN"], "media")
    assert {n.campo for n in lib.no_extraido} == {"codificacion", "directiva", "unidades_programa"}
    decl, func = lib.unidades_programa
    assert (decl.nombre, decl.codigo.texto, decl.confianza) == ("DECL_SOLA", "PROCEDURE decl_sola;", "alta")
    assert (func.confianza, func.no_extraido[0].campo, "'é'" in func.codigo.texto) == ("media", "codigo", True)


@pytest.mark.parametrize("contenido", [b"", b"\n\n", b"-- solo comentario\n"])
def test_pld_vacio_falla(tmp_path, contenido):
    f = tmp_path / "v.pld"
    f.write_bytes(contenido)
    with pytest.raises(ValueError):
        ExtractorPld().extraer(f, f.name, "0")
