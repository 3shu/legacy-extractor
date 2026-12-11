# Funciones comunes de scripts/apex.sh y scripts/react.sh (se carga con `.`, no se ejecuta).
# Estado: scripts/.activo/<tecnologia> guarda el cliente levantado (uno por tecnología).
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ESTADO="$RAIZ/scripts/.activo"
COMPOSE=(docker compose --env-file "$RAIZ/.env" -f "$RAIZ/docker/compose.yaml")
mkdir -p "$ESTADO"

error() { echo "ERROR: $*" >&2; exit 1; }

# Cliente activo de una tecnología ("" si no hay).
activo() { cat "$ESTADO/$1" 2>/dev/null || true; }

# Impide levantar un segundo cliente de la misma tecnología.
reservar() {  # <tecnologia> <cliente>
    local actual; actual="$(activo "$1")"
    if [[ -n "$actual" && "$actual" != "$2" ]]; then
        error "$1 ya tiene levantado el cliente '$actual'. Deténlo primero: scripts/$1.sh bajar"
    fi
    echo "$2" > "$ESTADO/$1"
}

# Levanta los servicios pedidos de docker/compose.yaml y espera a que la BD responda.
subir_bd() {  # [servicios...]
    "${COMPOSE[@]}" up -d "$@"
    echo "Esperando a lx-oracle..."
    for _ in $(seq 120); do
        docker exec lx-oracle /opt/oracle/healthcheck.sh >/dev/null 2>&1 && return 0
        sleep 5
    done
    error "lx-oracle no respondió en 10 minutos (docker logs lx-oracle)"
}

# Apaga lx-oracle solo si la otra tecnología no tiene un cliente levantado.
bajar_bd_si_libre() {  # <otra_tecnologia>
    if [[ -n "$(activo "$1")" ]]; then
        echo "lx-oracle sigue encendida: $1 tiene levantado '$(activo "$1")'."
    else
        "${COMPOSE[@]}" stop oracle
    fi
}
