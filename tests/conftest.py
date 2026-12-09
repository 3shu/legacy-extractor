"""Utilidades comunes de prueba."""

from __future__ import annotations

from pathlib import Path

import pytest

from legacy_extractor.model import Codigo, Formulario, Origen, Trigger


class ExtractorFalso:
    """Extractor mínimo para probar la canalización sin depender de formatos Oracle.

    - Contenido 'FALLA' -> lanza excepción (prueba de robustez).
    - Cuenta las llamadas para verificar la caché.
    """

    nombre = "falso"
    version = "1"
    tipos_archivo = ("xml_forms",)

    def __init__(self, confianza: str = "alta"):
        self.llamadas = 0
        self.confianza = confianza

    def extraer(self, ruta: Path, relativa: str, sha256: str):
        self.llamadas += 1
        texto = ruta.read_text(encoding="utf-8", errors="replace")
        if "FALLA" in texto:
            raise ValueError("archivo corrupto simulado")
        nombre = ruta.name.split("_fmb")[0].upper()
        origen = Origen(fuente="xml_oficial", archivo=relativa, sha256=sha256, linea=1)
        return [
            Formulario(
                id=f"formulario:{nombre}",
                nombre=nombre,
                origen=origen,
                confianza=self.confianza,
                triggers=[
                    Trigger(
                        nombre="WHEN-NEW-FORM-INSTANCE",
                        nivel="formulario",
                        ambito="FORM",
                        origen=origen,
                        confianza=self.confianza,
                        codigo=Codigo(texto=texto, lineas=texto.count("\n") + 1),
                    )
                ],
            )
        ]


@pytest.fixture
def entrada(tmp_path: Path) -> Path:
    d = tmp_path / "entrada"
    (d / "sub carpeta").mkdir(parents=True)
    (d / "ORDERS_fmb.xml").write_text("BEGIN NULL; END;", encoding="utf-8")
    (d / "sub carpeta" / "clientes con espacio_fmb.xml").write_text("BEGIN :GLOBAL.X := 'ñ'; END;", encoding="utf-8")
    (d / "MENU.MMB").write_bytes(b"\x00\x01binario")
    (d / "notas.txt").write_text("ignorar", encoding="utf-8")
    (d / ".oculto").mkdir()
    (d / ".oculto" / "X_fmb.xml").write_text("no se procesa", encoding="utf-8")
    return d


@pytest.fixture
def muestras_xml() -> Path:
    """Carpeta de XML reales de frmf2xml ($LX_MUESTRAS_XML, por defecto ../muestras-xml).

    Rutas relativas se resuelven contra la raíz del proyecto. Si falta o está vacía, la
    prueba se omite (no falla): las muestras no viven en el repositorio.
    """
    import os

    from legacy_extractor.cli import RAIZ_PROYECTO

    carpeta = Path(os.environ.get("LX_MUESTRAS_XML", "../muestras-xml"))
    if not carpeta.is_absolute():
        carpeta = (RAIZ_PROYECTO / carpeta).resolve()
    if not carpeta.is_dir() or not any(carpeta.glob("*.xml")):
        pytest.skip(f"Sin muestras XML reales en {carpeta} (definir LX_MUESTRAS_XML)")
    return carpeta


@pytest.fixture
def muestras_bin() -> Path:
    """Carpeta de binarios reales (.fmb...) cuyo XML está en $LX_MUESTRAS_XML ($LX_MUESTRAS_BIN, por defecto ../muestras-bin).

    Mismas reglas que `muestras_xml`: rutas relativas contra la raíz del proyecto; si falta, se omite.
    """
    import os

    from legacy_extractor.cli import RAIZ_PROYECTO

    carpeta = Path(os.environ.get("LX_MUESTRAS_BIN", "../muestras-bin"))
    if not carpeta.is_absolute():
        carpeta = (RAIZ_PROYECTO / carpeta).resolve()
    if not carpeta.is_dir() or not any(carpeta.glob("*.fmb")):
        pytest.skip(f"Sin binarios reales en {carpeta} (definir LX_MUESTRAS_BIN)")
    return carpeta
