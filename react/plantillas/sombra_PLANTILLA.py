"""Modo sombra del formulario <FORM> (módulo <MÓDULO>): camino legado (Oracle) frente a la API NestJS.

Copiar a clientes/<c>/react/<MÓDULO>/sombra/sombra_<form>.py. Cada caso ejecuta LA MISMA operación por dos caminos
independientes y compara (sombra/lx_sombra.py):

  LEGADO  : solo lo que vive en la BD (paquetes, funciones, triggers de BD) y el código de los triggers/unidades
            del .fmb con UN único cambio mecánico: :BLOQUE.ITEM -> bind (bind_items). Nada traducido a mano.
            Si bind_items lanza NoCubre (built-in de Forms, :GLOBAL/:SYSTEM/:PARAMETER), el caso va a "no cubre"
            y se comprueba en el navegador (PRUEBAS.md).
  MODERNO : la API por HTTP, con sesión del mismo usuario de BD (LX_SOMBRA_USUARIO).

Uso (raíz de legacy-extractor; lx-oracle y la API del cliente levantados; LX_SOMBRA_* en .env):
  .venv/bin/python clientes/<c>/react/<MÓDULO>/sombra/sombra_<form>.py

EFECTOS EN LA BD: <qué filas desechables crea cada caso>. Solo contra lx-oracle, nunca contra la BD del cliente.
Salida: RESULTADOS_SOMBRA_<FORM>.md junto a este archivo; código de salida = número de diferencias.
"""

import sys
from pathlib import Path

import oracledb

RAIZ = next(p for p in Path(__file__).resolve().parents if (p / "sombra" / "lx_sombra.py").is_file())
sys.path.insert(0, str(RAIZ))
from sombra.lx_sombra import Sombra, bind_items, iguales_dinero  # noqa: E402

s = Sombra("<FORM>", Path(__file__).parent)
N = oracledb.NUMBER


@s.caso("función de la BD frente a la API")
def _():
    # Origen: <id de TRAZABILIDAD.md, p. ej. TRIGGER:BLOQUE.ITEM.WHEN-VALIDATE-ITEM>
    legado = s.plsql("BEGIN :r := <paquete>.<funcion>(:p); END;", {"r": N, "p": 1})["r"]
    estado, cuerpo = s.api("GET", "/api/<mod>/<form>/<ruta>/1")
    s.comparar("<qué se compara> (p=1)", legado, cuerpo.get("<campo>") if estado == 200 else f"http {estado}", iguales_dinero)


@s.caso("código del trigger con :BLOQUE.ITEM como binds")
def _():
    # Texto del trigger tal cual sale del modelo (modelo/formulario/<FORM>.json); bind_items solo cambia los :B.I.
    codigo, binds = bind_items("""<código del trigger>""")
    valores = {b: None for b in binds}  # entradas del escenario; las salidas como N u oracledb.STRING
    legado = s.plsql(f"BEGIN {codigo} END;", valores)
    estado, cuerpo = s.api("POST", "/api/<mod>/<form>", {"<campo>": "<valor>"})
    s.comparar("<qué se compara>", legado, cuerpo)


# Errores de negocio: el mismo ORA-20xxx en ambos lados (la API responde 409 {code, message}).
# s.comparar("guarda 20001 ...", s.codigo_error("BEGIN ...; END;", {...}), cuerpo.get("code"))

if __name__ == "__main__":
    sys.exit(s.informe())
