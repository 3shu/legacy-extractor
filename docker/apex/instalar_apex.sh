#!/usr/bin/env bash
# Instala APEX 26.2 en FREEPDB1 de lx-oracle, levanta ORDS y crea el workspace de migración.
# Idempotente: cada paso comprueba si ya está hecho. Nunca recrea lx-oracle.
#
#   docker/apex/instalar_apex.sh ~/Downloads/apex_26.2.zip      # desde cualquier carpeta
#
# Requiere en .env: LX_DB_ADMIN_PASSWORD, LX_APEX_DIR, LX_APEX_ADMIN_PASSWORD, LX_APEX_WORKSPACE.
# La instalación de APEX la hace el entrypoint de la imagen ORDS (apxsilentins.sql) al ver que falta
# en la BD; tarda varios minutos la primera vez.
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; . ./.env; set +a
: "${LX_APEX_DIR:?Defina LX_APEX_DIR en .env}" "${LX_APEX_ADMIN_PASSWORD:?Defina LX_APEX_ADMIN_PASSWORD en .env}"
WS=${LX_APEX_WORKSPACE:-LX_MIGRA}
COMPOSE=(docker compose --env-file .env -f docker/compose.yaml)

sql_sys() {  # SQL por stdin, como SYSDBA en FREEPDB1
  { echo "whenever sqlerror exit failure"; echo "set feedback off heading off pages 0"
    echo "alter session set container=FREEPDB1;"; cat; } | docker exec -i lx-oracle sqlplus -s / as sysdba
}

# 1. Archivos de APEX fuera del proyecto (el zip trae la carpeta "apex/").
if [ ! -f "$LX_APEX_DIR/apxsilentins.sql" ]; then
  zip=${1:?Falta $LX_APEX_DIR; uso: instalar_apex.sh <apex_26.2.zip>}
  [ "$(basename "$LX_APEX_DIR")" = apex ] || { echo "LX_APEX_DIR debe terminar en /apex" >&2; exit 1; }
  mkdir -p "$(dirname "$LX_APEX_DIR")"
  unzip -q "$zip" -d "$(dirname "$LX_APEX_DIR")"
fi

# 2. BD arriba; APEX necesita trabajos en segundo plano (la imagen slim trae job_queue_processes=1).
"${COMPOSE[@]}" up -d oracle
until docker exec lx-oracle healthcheck.sh >/dev/null 2>&1; do sleep 5; done
docker exec -i lx-oracle sqlplus -s / as sysdba <<'EOF'
alter system set job_queue_processes=20 scope=both;
EOF

# 3. ORDS: instala APEX si falta y arranca. Esperar a que APEX esté en la BD y ORDS responda.
"${COMPOSE[@]}" up -d ords
echo "Esperando a ORDS (la primera vez instala APEX: varios minutos; ver 'docker logs -f lx-ords')..."
for _ in $(seq 1 180); do
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:${LX_ORDS_PUERTO:-8080}/ords/" || true)
  [[ "$code" =~ ^(200|301|302)$ ]] && break
  docker ps -q -f name=^lx-ords$ | grep -q . || { echo "lx-ords se detuvo:" >&2; docker logs --tail 30 lx-ords >&2; exit 1; }
  sleep 10
done
echo "ORDS: HTTP $code"
echo "APEX en la BD: $(sql_sys <<<'select version_no from apex_release;' | tr -d '[:space:]')"

# 4. Contraseña del ADMIN de la instancia (la imagen la deja en un valor fijo) y workspace con su administrador.
sql_sys <<EOF
declare
  l_ws_id number;
begin
  apex_util.set_workspace('INTERNAL');
  apex_util.edit_user(p_user_id => apex_util.get_user_id('ADMIN'), p_user_name => 'ADMIN',
                      p_web_password => '${LX_APEX_ADMIN_PASSWORD}', p_new_password => '${LX_APEX_ADMIN_PASSWORD}',
                      p_change_password_on_first_use => 'N');
  select max(workspace_id) into l_ws_id from apex_workspaces where workspace = '${WS}';
  if l_ws_id is null then
    apex_instance_admin.add_workspace(p_workspace => '${WS}', p_primary_schema => 'APP_DATA');
  end if;
  apex_util.set_workspace('${WS}');
  if apex_util.get_user_id('ADMIN') is null then
    apex_util.create_user(p_user_name => 'ADMIN', p_web_password => '${LX_APEX_ADMIN_PASSWORD}',
                          p_developer_privs => 'ADMIN:CREATE:DATA_LOADER:EDIT:HELP:MONITOR:SQL',
                          p_change_password_on_first_use => 'N');
  end if;
  commit;
end;
/
select 'Workspace: ' || workspace_name || ' (esquema ' || schema || ')' from apex_workspace_schemas where workspace_name = '${WS}';
EOF
echo "App Builder: http://localhost:${LX_ORDS_PUERTO:-8080}/ords/apex  (workspace ${WS}, usuario ADMIN)"
