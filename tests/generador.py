"""Generador de un sistema Oracle Forms SINTÉTICO de tamaño configurable (prueba de rendimiento, paso 9).

Escribe XML con el formato de frmf2xml (el mismo que los fixtures de tests/fixtures/sinteticos), .pld,
XML de reportes (copias renombradas de SINT_REP.xml, formato SUPUESTO) y las instantáneas de BD de
tests/fixtures/bd. Es determinista: misma n -> mismos bytes.

Uso manual:  .venv/bin/python tests/generador.py <carpeta> <n_formularios> [bloques] [items]
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr

FIXTURES = Path(__file__).parent / "fixtures"
NL = "&#10;"  # frmf2xml escapa dos veces los saltos de línea del código


def _codigo(*lineas: str) -> str:
    # quoteattr convierte & en &amp;: queda el literal &#10; tras parsear, como en frmf2xml.
    return quoteattr(NL.join(lineas))


def _formulario(i: int, n: int, bloques: int, items: int) -> str:
    nombre = f"GEN_F{i:04d}"
    destino = f"GEN_F{(i + 1) % n:04d}"
    lib = f"GEN_L{i // 10:03d}"
    partes = [
        "<?xml version = '1.0' encoding = 'UTF-8'?>",
        '<Module version="122010400" xmlns="http://xmlns.oracle.com/Forms">',
        f'   <FormModule Name="{nombre}" Title="Formulario {i}" MenuModule="GEN_M{i // 20:03d}">',
        f'      <AttachedLibrary Name="{lib}" LibraryLocation="{lib}" LibrarySource="File"/>',
    ]
    for b in range(bloques):
        tabla = f"TABLA_{(i * bloques + b) % 97:02d}"
        partes.append(f'      <Block Name="B{b}" QueryDataSourceName="{tabla}" DMLDataName="{tabla}">')
        for t in range(items):
            partes.append(
                f'         <Item Name="I{t}" Prompt="Ítem {t}" ItemType="Text Item" ColumnName="COL_{t}" '
                f'DataType="{"Number" if t % 3 else "Char"}" CanvasName="CV"{" Required=\"true\"" if t == 0 else ""}/>'
            )
        partes.append(
            '         <Trigger Name="WHEN-VALIDATE-ITEM" TriggerText='
            + _codigo(
                f"IF :B{b}.I0 IS NULL THEN",
                "  MESSAGE('Obligatorio');",
                "  RAISE FORM_TRIGGER_FAILURE;",
                "END IF;",
                f"SELECT COUNT(*) INTO :B{b}.I1 FROM {tabla} WHERE COL_0 = :B{b}.I0;",
            )
            + "/>"
        )
        partes.append(
            '         <Trigger Name="POST-QUERY" TriggerText='
            + _codigo(f":B{b}.I2 := pkg_gen{i // 10}.calcula(:B{b}.I1);", f":GLOBAL.ULTIMO := :B{b}.I0;")
            + "/>"
        )
        partes.append("      </Block>")
    partes += [
        '      <Canvas Name="CV" WindowName="W"/>',
        '      <ProgramUnit Name="NAVEGA" ProgramUnitType="Procedure" ProgramUnitText='
        + _codigo("PROCEDURE navega IS", "BEGIN", f"  CALL_FORM('C:\\sistema\\forms\\{destino}.fmx', NO_HIDE);", "END;")
        + "/>",
        '      <Trigger Name="WHEN-NEW-FORM-INSTANCE" TriggerText='
        + _codigo("BEGIN", "  :GLOBAL.ORIGEN := :SYSTEM.CURRENT_FORM;", "  navega;", "END;")
        + "/>",
        '      <Window Name="W" Title="Ventana"/>',
        "   </FormModule>",
        "</Module>",
        "",
    ]
    return "\n".join(partes)


def _libreria(j: int) -> str:
    return "\n".join([
        f"PACKAGE pkg_gen{j} IS",
        "  -- SINTÉTICO",
        "  FUNCTION calcula(p NUMBER) RETURN NUMBER;",
        f"END pkg_gen{j};",
        "",
        "",
        f"PACKAGE BODY pkg_gen{j} IS",
        "  FUNCTION calcula(p NUMBER) RETURN NUMBER IS",
        "    v NUMBER;",
        "  BEGIN",
        f"    SELECT SUM(COL_1) INTO v FROM TABLA_{j % 97:02d} WHERE COL_0 = p;",
        "    RETURN NVL(v, 0);",
        "  END;",
        f"END pkg_gen{j};",
        "",
    ])


def _menu(k: int, n: int) -> str:
    items = "\n".join(
        f'         <MenuItem Name="MI_{f:04d}" Label="Formulario {f}" MenuItemCode='
        + _codigo(f"CALL_FORM('GEN_F{f:04d}');")
        + "/>"
        for f in range(k * 20, min(n, k * 20 + 20))
    )
    return "\n".join([
        "<?xml version = '1.0' encoding = 'UTF-8'?>",
        '<Module version="122010400" xmlns="http://xmlns.oracle.com/Forms">',
        f'   <MenuModule Name="GEN_M{k:03d}" MainMenu="MENU_P">',
        '      <Menu Name="MENU_P">',
        items,
        "      </Menu>",
        "   </MenuModule>",
        "</Module>",
        "",
    ])


def generar(carpeta: Path, n: int, bloques: int = 5, items: int = 15) -> dict[str, int]:
    """Escribe el sistema en `carpeta` y devuelve cuántos archivos de cada tipo creó."""
    (carpeta / "forms").mkdir(parents=True, exist_ok=True)
    (carpeta / "libs").mkdir(exist_ok=True)
    (carpeta / "menus").mkdir(exist_ok=True)
    (carpeta / "reportes").mkdir(exist_ok=True)
    (carpeta / "bd").mkdir(exist_ok=True)
    for i in range(n):
        (carpeta / "forms" / f"GEN_F{i:04d}_fmb.xml").write_text(_formulario(i, n, bloques, items), encoding="utf-8")
    n_libs = (n + 9) // 10
    for j in range(n_libs):
        (carpeta / "libs" / f"GEN_L{j:03d}.pld").write_text(_libreria(j), encoding="utf-8")
    n_menus = (n + 19) // 20
    for k in range(n_menus):
        (carpeta / "menus" / f"GEN_M{k:03d}_mmb.xml").write_text(_menu(k, n), encoding="utf-8")
    rep = (FIXTURES / "sinteticos" / "reportes" / "SINT_REP.xml").read_text(encoding="utf-8")
    for r in range(n_libs):
        (carpeta / "reportes" / f"GEN_R{r:03d}.xml").write_text(rep.replace("SINT_REP", f"GEN_R{r:03d}"), encoding="utf-8")
    for f in sorted((FIXTURES / "bd").glob("*.lxbd.json")):
        shutil.copy(f, carpeta / "bd" / f.name)
    return {"formularios": n, "librerias": n_libs, "menus": n_menus, "reportes": n_libs, "bd": 3}


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    print(generar(Path(a[0]), int(a[1]), *map(int, a[2:4])))
