#!/bin/sh
# Envoltorio Linux/Unix de convertir.py. Uso:
#   ./convertir.sh --entrada /ruta/fuentes --salida /ruta/convertidos [--dry-run] [--timeout 600]
# Variables opcionales: FORMS_INSTANCE (o FORMS_BUILDER_HOME), LX_FRMF2XML, LX_FRMCMP,
# LX_RWCONVERTER, LX_RW_USERID. NLS_LANG y el locale los fija convertir.py (AL32UTF8 + C.UTF-8).
DIR=$(cd "$(dirname "$0")" && pwd)
PY=$(command -v python3 || command -v python) || { echo "Se necesita python3 (3.6 o superior)." >&2; exit 2; }
exec "$PY" "$DIR/convertir.py" "$@"
