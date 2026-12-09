# Instalación en macOS (fase analizar)

La fase **analizar** corre en la Mac. No necesita Oracle Forms ni conexión a internet una vez
instaladas las dependencias.

## Requisitos

| Elemento | Versión | Notas |
|---|---|---|
| macOS | probado en Tahoe 26, Apple Silicon (M4 Pro) | Intel debería funcionar (todo es Python), no probado |
| Python | 3.11 o superior (probado con 3.13 de Homebrew) | `brew install python@3.13` |
| Docker + Colima | opcional | solo para la base de datos local de pruebas |

Dependencias de Python (se instalan solas): pydantic, lxml, oracledb (modo *thin*, sin Instant
Client), jinja2, PyYAML; pytest para las pruebas.

## Instalación

```bash
cd legacy-extractor
python3.13 -m venv .venv
.venv/bin/pip install -e ".[test]"
.venv/bin/legacy-extractor --version     # legacy-extractor 0.1.0 (esquema 1.3.0)
.venv/bin/pytest -q                      # pruebas
```

`lx` es un alias de `legacy-extractor`.

## Configuración (`.env`)

Copiar `.env.example` a `.env` (está fuera de git). Variables:

| Variable | Uso |
|---|---|
| `LX_DB_USER`, `LX_DB_PASSWORD`, `LX_DB_DSN` | `db-extraer` (opcional). DSN `host:puerto/servicio` |
| `LX_DB_ADMIN_PASSWORD` | solo la BD local de `docker/compose.yaml` |
| `LX_MUESTRAS_XML`, `LX_MUESTRAS_BIN` | solo pruebas: XML reales de frmf2xml y sus binarios. Si faltan, esas pruebas se omiten |
| `LX_RENDIMIENTO_N` | solo pruebas: formularios del sistema sintético de `tests/test_rendimiento.py` (50) |

Las credenciales solo se leen del entorno o de `.env`; nunca van en argumentos.

## Base de datos local de pruebas (opcional)

```bash
colima start
docker compose --env-file .env -f docker/compose.yaml up -d
docker logs -f lx-oracle          # esperar "DATABASE IS READY TO USE!"
.venv/bin/legacy-extractor db-extraer --salida /tmp/bd --esquemas APP_DATA,LX_SINT
```

Imagen `gvenzl/oracle-free:23` completa (arm64 nativa; la `-slim` no admite APEX), puerto 1522 de la Mac, usuario de solo
lectura `LX_DB_USER`. Si el puerto 1522 no responde con Colima, ver `context.md` §5 (fila Colima):
el reenvío de puertos de Lima puede caerse; `colima restart` o el túnel SSH indicado allí lo
resuelven.

## Uso

```bash
.venv/bin/legacy-extractor todo --entrada <convertidos> --salida <salida> [--modulos config/modulos.yaml]
.venv/bin/legacy-extractor validar-modelo <salida>
.venv/bin/legacy-extractor comparar <salida_a> <salida_b>
```

Detalle del flujo completo en [GUIA_CLIENTE.md](GUIA_CLIENTE.md).

## Rendimiento medido

Sistema sintético (`tests/generador.py`, formularios de 10 bloques × 20 ítems), MacBook Pro M4 Pro:

| Formularios (archivos) | Entrada | Primera ejecución | Desde caché | Memoria máxima (RSS) |
|---|---|---|---|---|
| 500 (628) | 15 MB | 6,6 s | — | 0,68 GB |
| 1000 (1253) | 33 MB | 13,4 s | 8,5 s | 1,3 GB |

Tiempo y memoria crecen de forma lineal (todo el modelo se mantiene en memoria). Para medir en
otra máquina: `LX_RENDIMIENTO_N=1000 .venv/bin/pytest -q -s tests/test_rendimiento.py`.
