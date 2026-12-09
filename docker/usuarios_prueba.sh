#!/bin/bash
# Crea o actualiza LX_VENDEDOR (rol LX_VENTAS) y LX_CONSULTA en lx-oracle (docker/sql/usuarios_prueba.sql).
# Idempotente. Contraseñas: LX_PRUEBA_VENDEDOR_PASSWORD y LX_PRUEBA_CONSULTA_PASSWORD del .env de la raíz;
# viajan por stdin, nunca en la línea de comandos.
#   docker/usuarios_prueba.sh
set -euo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"
set -a; . "$raiz/.env"; set +a
: "${LX_PRUEBA_VENDEDOR_PASSWORD:?Defina LX_PRUEBA_VENDEDOR_PASSWORD en .env}"
: "${LX_PRUEBA_CONSULTA_PASSWORD:?Defina LX_PRUEBA_CONSULTA_PASSWORD en .env}"

salida="$(printf 'DEFINE vendedor = "%s"\nDEFINE consulta = "%s"\n@/lx-sql/usuarios_prueba.sql\nexit\n' \
  "$LX_PRUEBA_VENDEDOR_PASSWORD" "$LX_PRUEBA_CONSULTA_PASSWORD" \
  | docker exec -i lx-oracle sqlplus -s / as sysdba)"
echo "$salida"
if grep -qE 'ORA-|SP2-' <<<"$salida"; then
  echo "LX: error al crear los usuarios de prueba" >&2
  exit 1
fi
echo "LX: usuarios de prueba listos (LX_VENDEDOR, LX_CONSULTA)"
