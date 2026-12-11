#!/usr/bin/env bash
# Levanta o detiene la aplicación APEX de un cliente (uno a la vez).
#   scripts/apex.sh subir <cliente>   BD + ORDS, compila <MÓDULO>/sql/*.sql e importa aplicacion/ (APEXlang)
#   scripts/apex.sh bajar             apaga ORDS (y la BD si React no está levantado)
#   scripts/apex.sh estado
# Fuente: clientes/<cliente>/apex/. Entorno y requisitos: docs/guia-apex-local.md.
. "$(dirname "$0")/comun.sh"
SQLCL="${LX_SQLCL:-/Users/3shumac/Documents/apps/oracle/sqlcl/bin/sql}"

subir() {
    local cliente="${1:?Uso: scripts/apex.sh subir <cliente>}"
    local dir="$RAIZ/clientes/$cliente/apex"
    [[ -f "$dir/aplicacion/application.apx" ]] || error "no existe $dir/aplicacion/application.apx"
    [[ -x "$SQLCL" ]] || error "SQLcl no está en $SQLCL (defina LX_SQLCL)"
    reservar apex "$cliente"

    subir_bd oracle ords
    set -a; . "$RAIZ/.env"; set +a
    local url="http://localhost:${LX_ORDS_PUERTO:-8080}/ords/"
    echo "Esperando a ORDS ($url)..."
    for _ in $(seq 120); do
        curl -s -o /dev/null -f "$url" -L && break
        sleep 5
    done

    # Paquetes de todos los módulos (create or replace: se puede repetir) y luego la app completa.
    local guion="" f
    # Primero los paquetes extraídos por planificar (LX_<FORM>.pks/.pkb, paso 12e): el manual_pkg puede llamarlos.
    for f in "$dir"/*/sql/*.pks "$dir"/*/sql/*.pkb "$dir"/*/sql/*.sql; do [[ -f "$f" ]] && guion+="@\"$f\""$'\n'; done
    (cd "$dir" && "$SQLCL" -S "APP_DATA/${LX_APP_DATA_PASSWORD}@localhost:1522/FREEPDB1" <<SQL)
whenever sqlerror exit failure
$guion
select object_name, object_type from user_objects where status = 'INVALID';
apex validate -input aplicacion
apex import -input aplicacion
exit
SQL
    local alias
    alias="$(sed -n 's/^app \([A-Za-z0-9_]*\) (.*/\1/p' "$dir/aplicacion/application.apx" | head -1 | tr '[:upper:]' '[:lower:]')"
    echo
    echo "APEX de '$cliente' levantado: ${url}r/$(echo "${LX_APEX_WORKSPACE:-LX_MIGRA}" | tr '[:upper:]' '[:lower:]')/$alias/home"
}

bajar() {
    local cliente; cliente="$(activo apex)"
    "${COMPOSE[@]}" stop ords
    rm -f "$ESTADO/apex"
    bajar_bd_si_libre react
    echo "APEX detenido${cliente:+ (era '$cliente')}."
}

case "${1:-}" in
    subir) subir "${2:-}" ;;
    bajar) bajar ;;
    estado) a="$(activo apex)"; echo "apex: ${a:-ninguno}" ;;
    *) echo "Uso: scripts/apex.sh subir <cliente> | bajar | estado" >&2; exit 2 ;;
esac
