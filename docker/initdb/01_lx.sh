#!/bin/bash
# Inicialización de la BD de pruebas de legacy-extractor (una sola vez, al crear la BD).
# Las semillas de AWS se escribieron para XE (PDB XEPDB1); aquí la PDB es FREEPDB1:
# se sustituye al vuelo, sin modificar los originales (montados en solo lectura).

for f in app_data_packages.sql apex_sample_seed.sql; do
  echo "LX: semilla AWS ${f}"
  { sed 's/XEPDB1/FREEPDB1/g' "/semillas-aws/${f}"; echo "exit"; } | sqlplus -s / as sysdba
done

echo "LX: esquema sintético"
echo "exit" | sqlplus -s / as sysdba @/lx-sql/sinteticos.sql

echo "LX: usuario de solo lectura ${LX_DB_USER}"
sqlplus -s / as sysdba <<EOF
ALTER SESSION SET CONTAINER = FREEPDB1;
CREATE USER ${LX_DB_USER} IDENTIFIED BY "${LX_DB_PASSWORD}";
GRANT CREATE SESSION, SELECT ANY DICTIONARY TO ${LX_DB_USER};
exit
EOF

# Usuarios de prueba del motor React (paso 12); sin contraseñas en .env, se omiten (docker/usuarios_prueba.sh).
if [ -n "${LX_PRUEBA_VENDEDOR_PASSWORD:-}" ] && [ -n "${LX_PRUEBA_CONSULTA_PASSWORD:-}" ]; then
  echo "LX: usuarios de prueba LX_VENDEDOR, LX_CONSULTA"
  printf 'DEFINE vendedor = "%s"\nDEFINE consulta = "%s"\n@/lx-sql/usuarios_prueba.sql\nexit\n' \
    "$LX_PRUEBA_VENDEDOR_PASSWORD" "$LX_PRUEBA_CONSULTA_PASSWORD" | sqlplus -s / as sysdba
fi
