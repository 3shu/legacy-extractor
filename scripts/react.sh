#!/usr/bin/env bash
# Levanta o detiene la app React + NestJS de un cliente (uno a la vez).
#   scripts/react.sh subir <cliente>   BD + API + web en segundo plano (logs en scripts/.activo/)
#   scripts/react.sh bajar             detiene API y web (y la BD si APEX no está levantado)
#   scripts/react.sh estado
# Fuente: clientes/<cliente>/react/aplicacion/ (api/, web/, .env). Detalle: docs/guia-react-local.md.
. "$(dirname "$0")/comun.sh"

# Puertos de API y web del .env de la app del cliente activo.
puertos() {  # <dir_aplicacion>
    (set -a; . "$1/.env"; echo "${LX_REACT_API_PORT:?falta en $1/.env} ${LX_REACT_WEB_PORT:?falta en $1/.env}")
}

esperar_puerto() {  # <puerto> <log>
    for _ in $(seq 90); do
        lsof -nP -t -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1 && return 0
        sleep 2
    done
    error "nada escucha en el puerto $1 tras 3 minutos; revisa $2"
}

subir() {
    local cliente="${1:?Uso: scripts/react.sh subir <cliente>}"
    local app="$RAIZ/clientes/$cliente/react/aplicacion"
    [[ -f "$app/.env" ]] || error "no existe $app/.env (copiar de .env.example)"
    local api web; read -r api web < <(puertos "$app")
    reservar react "$cliente"

    subir_bd oracle
    local parte
    for parte in api web; do
        [[ -d "$app/$parte/node_modules" ]] || (cd "$app/$parte" && npm ci)
    done
    local p
    for parte in api web; do
        p="$api"; [[ $parte == web ]] && p="$web"
        lsof -nP -t -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1 && continue
        (cd "$app/$parte" && nohup npm run dev > "$ESTADO/react-$parte.log" 2>&1 &)
        esperar_puerto "$p" "$ESTADO/react-$parte.log"
    done
    echo
    echo "React de '$cliente' levantado: web http://localhost:$web  ·  API http://localhost:$api/api/docs"
    echo "Logs: $ESTADO/react-api.log y react-web.log"
}

bajar() {
    local cliente; cliente="$(activo react)"
    if [[ -n "$cliente" ]]; then
        local app="$RAIZ/clientes/$cliente/react/aplicacion" api web pids
        read -r api web < <(puertos "$app")
        # ponytail: se detiene lo que escucha en los puertos del cliente; npm termina al morir su proceso node.
        pids="$(lsof -nP -t -iTCP:"$api" -iTCP:"$web" -sTCP:LISTEN 2>/dev/null || true)"
        [[ -n "$pids" ]] && kill $pids
    fi
    rm -f "$ESTADO/react"
    bajar_bd_si_libre apex
    echo "React detenido${cliente:+ (era '$cliente')}."
}

case "${1:-}" in
    subir) subir "${2:-}" ;;
    bajar) bajar ;;
    estado) a="$(activo react)"; echo "react: ${a:-ninguno}" ;;
    *) echo "Uso: scripts/react.sh subir <cliente> | bajar | estado" >&2; exit 2 ;;
esac
