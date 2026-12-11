# Levantar todo en local: BD del cliente, pipeline y app React + NestJS

Recorrido de punta a punta en una Mac Apple Silicon con Colima, verificado el 2026-12-09 con el piloto FIANZAS de
La Regional. Los comandos se ejecutan desde la raíz de `legacy-extractor`. Lo que ya explican otras guías se enlaza:

- instalación de herramientas: [INSTALACION_MACOS.md](INSTALACION_MACOS.md);
- importar el volcado `.dmp` del cliente: [guia-bd-cliente-local.md](guia-bd-cliente-local.md);
- detalles de la app React + NestJS: [guia-react-local.md](guia-react-local.md);
- conversión en la VM de Forms: [VM_ORACLE_FORMS.md](VM_ORACLE_FORMS.md); Forms en ejecución (el "antes"):
  [guia-forms-runtime.md](guia-forms-runtime.md).

No hay contraseñas ni datos del cliente aquí: todo valor secreto vive en `.env` (fuera de git).

## 1. Requisitos y comprobación rápida

```bash
colima list                      # perfil default: aarch64, 4 CPU, 8 GiB, 100 GiB, runtime docker, vmType vz
docker ps --format '{{.Names}} {{.Status}}'
.venv/bin/python --version       # 3.13
node --version && npm --version  # Node 24, npm 11
```

Colima reemplaza a Docker Desktop: `docker` y `docker compose` funcionan igual, pero hay que encender la VM de
Colima antes (`colima start`) y, con Colima, un puerto publicado como `127.0.0.1:1522` no llega a la Mac; por eso
`docker/compose.yaml` publica `1522:1521` sin IP. Con Docker Desktop no hace falta `colima start`.

## 2. Encender la BD

```bash
colima start                     # usa ~/.colima/default/colima.yaml (los parámetros de arriba); ~30 s
docker compose --env-file .env -f docker/compose.yaml up -d oracle
docker exec lx-oracle healthcheck.sh && echo BD lista   # repetir hasta que diga "BD lista" (~1 min en frío)
```

Se levanta solo el servicio `oracle` (contenedor `lx-oracle`, `localhost:1522/FREEPDB1`). `up -d` sin nombre de
servicio también levanta ORDS/APEX (`lx-ords`), que aquí no hace falta.

Comprobar que el esquema del cliente está importado (cuenta sus objetos; debe dar varios miles):

```bash
docker exec -i lx-oracle bash -c 'sqlplus -s "system/$ORACLE_PASSWORD@localhost:1521/FREEPDB1"' <<'EOF'
select owner, count(*) from dba_objects where owner = '<ESQUEMA>' group by owner;
EOF
```

Si no aparece, importarlo con [guia-bd-cliente-local.md](guia-bd-cliente-local.md).

**Nunca** `docker compose ... down -v`: borra el volumen `lx-oradata-completa` con todo lo importado (y APEX).

## 3. Pipeline del cliente (desde `convertidos/`)

La conversión `.fmb/.pll → XML/.pld` ya está hecha en `clientes/<c>/convertidos/` (se hace en la VM con
`convert/convertir.py`; ver [VM_ORACLE_FORMS.md](VM_ORACLE_FORMS.md)). La instantánea de la BD está en
`convertidos/bd/` (`db-extraer`, paso 4 de la guía de importación).

Tiempos medidos con 559 archivos (543 formularios):

| Paso | Comando | Tiempo |
|---|---|---|
| Entrada | `sh clientes/La_Regional/config/armar_entrada.sh` | 2 s |
| Modelo, docs, informes | `.venv/bin/legacy-extractor todo --entrada clientes/La_Regional/entrada --salida clientes/La_Regional/salida --modulos clientes/La_Regional/config/modulos.yaml` | 7 s con caché, 15 s sin ella |
| Validar | `.venv/bin/legacy-extractor validar-modelo clientes/La_Regional/salida` | 1 s |
| Patrones | `.venv/bin/legacy-extractor clasificar clientes/La_Regional/salida` | 6 s |
| Plan | `.venv/bin/legacy-extractor planificar clientes/La_Regional/salida --cliente clientes/La_Regional/config` | 1 s |
| Código | `.venv/bin/legacy-extractor generar clientes/La_Regional/salida FIANZAS --destino react --cliente clientes/La_Regional/config --destino-dir clientes/La_Regional/react` | < 1 s |

`generar` reescribe `generado/` y deja `manual/` como está. Resultado en
`clientes/La_Regional/react/FIANZAS/generado/` (trazabilidad, `TAREAS_IA.json`) y en `aplicacion/`.

## 4. App React + NestJS del cliente

Carpeta `clientes/La_Regional/react/aplicacion/`. Variables en su `.env` (nombres; valores en el archivo):
`LX_REACT_DB_DSN` (`localhost:1522/FREEPDB1`), `LX_REACT_API_PORT` (3110), `LX_REACT_WEB_PORT` (5283),
`LX_REACT_SESION_MINUTOS`, `VITE_API_URL` (`http://localhost:3110`).

Dos terminales:

```bash
# Terminal 1: API (compila y arranca)
cd clientes/La_Regional/react/aplicacion/api
npm run dev                      # "API en http://localhost:3110 · Swagger en http://localhost:3110/api/docs"
```

```bash
# Terminal 2: web
cd clientes/La_Regional/react/aplicacion/web
npm run dev                      # http://localhost:5283/
```

(`npm ci --offline` en cada carpeta solo la primera vez o si cambia `package-lock.json`.)

Abrir `http://localhost:5283/`: pide usuario y contraseña **de la BD**. El SQL generado no califica el esquema, así
que hoy se entra con el dueño del esquema importado; su contraseña es `LX_LR_PASSWORD` del `.env` de la raíz de
`legacy-extractor`. En el menú aparecen los 4 formularios de FIANZAS con el título de su ventana:

| Ruta | Formulario |
|---|---|
| `/fianzas/contfian` | CONTFIAN — Generación de Contrato de Fianzas |
| `/fianzas/firmfian` | FIRMFIAN — Personas autorizadas para firmas Fianzas |
| `/fianzas/hojafian` | HOJAFIAN — Hoja de Análisis del Afianzado |
| `/fianzas/planfian` | PLANFIAN — Configuracion de Plantillas de Fianza |

Cada bloque de datos es un listado paginado; un clic abre el modal (alta, cambio y borrado). En maestro-detalle el
detalle se consulta al elegir una fila del maestro.

Prueba rápida de la API sin navegador (`login.json` con `{"usuario": "...", "contrasena": "..."}`, bórrelo al
terminar):

```bash
curl -s -c /tmp/lx.cj -H 'Content-Type: application/json' --data @login.json http://localhost:3110/api/auth/login
curl -s -b /tmp/lx.cj http://localhost:3110/api/fianzas/planfian/b01
curl -s -b /tmp/lx.cj 'http://localhost:3110/api/fianzas/planfian/b02?b01_codprod=<valor>'   # detalle con filtro
```

Verificado el 2026-12-09: login correcto; 18 de 19 GET de FIANZAS responden 200 (listados y LOV), incluidos
detalles con sus filtros. La web sirve la pantalla de login (la entrada con datos por el navegador no la ejecuté).

### Limitación conocida: FIRMFIAN B01 responde 500

`GET /api/fianzas/firmfian/b01` → 500 por `ORA-00904`: el bloque usa la columna `STSFIA`, que no existe en el
volcado (de 2007). `planificar` ya la marca (`tipo_verificado: columna_no_existe` en `plan/FIRMFIAN.json`).
Remedios, sin tocar `generado/` a mano:

1. Volcado actual del cliente: probablemente la columna existe hoy. Reimportar y regenerar.
2. Si se confirma que no existe: que `generar` deje fuera del SQL las columnas `columna_no_existe` y las pase a
   pendiente-humano (cambio en el emisor, por aprobar).

## 5. Apagar y liberar recursos

1. Ctrl+C en las dos terminales (API y web).
2. `docker stop lx-oracle` (conserva los datos; `docker start lx-oracle` para volver).
3. `colima stop` (libera CPU y los 8 GiB de memoria de la VM).

## 6. Problemas frecuentes

- **`failed to connect to the docker API at unix:///…/.colima/default/docker.sock`**: Colima está apagado;
  `colima start`.
- **`docker inspect … .State.Health.Status` falla**: el contenedor no define healthcheck; usar
  `docker exec lx-oracle healthcheck.sh`.
- **`ORA-03405` al pasar varias consultas con `echo … | sqlplus`**: usar un here-doc (`<<'EOF'`) con una sentencia
  por línea.
- **`todo` no tiene `--sin-cache`**: para medir sin caché, usar otra carpeta de salida.
- **500 en un listado**: mirar la terminal de la API; `ORA-00904` = columna inexistente (ver limitación de arriba).
  Los errores de negocio y de restricciones (`ORA-20xxx`, 1, 1400, 2291, 2292…) salen como 409, no 500.
- **`tsc` se queja de rutas que no existen** en la web: `npx vite build` (o `npm run dev`) antes de `npm run build`
  regenera `routeTree.gen.ts`.
- **`test_bd_viva_coincide_con_fixtures` falla con la BD encendida**: `APP_DATA` tiene paquetes `MOD_*` de los
  pilotos APEX/React que no están en el fixture; no afecta a este recorrido.
