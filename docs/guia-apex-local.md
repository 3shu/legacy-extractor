# Guía — APEX local (APEX 26.2 + ORDS + SQLcl)

Entorno donde la skill `migrar-apex` compila, valida, importa y abre lo que genera. Verificado el 2026-12-05.

## Piezas

| Pieza | Dónde | Versión |
|---|---|---|
| BD | contenedor `lx-oracle` (`gvenzl/oracle-free:23`, **imagen completa**), volumen `docker_lx-oradata-completa`, puerto 1522, PDB `FREEPDB1` | Oracle 23.26 Free |
| APEX | instalado en `FREEPDB1`; archivos en `LX_APEX_DIR` (fuera del proyecto) | 26.2.0 |
| ORDS | contenedor `lx-ords` (`container-registry.oracle.com/database/ords:latest`, arm64), configuración en el volumen `docker_lx-ords-config` | 26.3.2 |
| SQLcl | `/Users/3shumac/Documents/apps/oracle/sqlcl/bin/sql` (descomprimido de `sqlcl-latest.zip`, sin instalar) | 26.3.2 |
| Workspace | `LX_MIGRA`, esquema `APP_DATA`, usuario `ADMIN` | — |

Variables en `.env` (documentadas en `.env.example`): `LX_APEX_DIR`, `LX_APEX_ADMIN_PASSWORD`, `LX_APEX_WORKSPACE`,
`LX_APP_DATA_PASSWORD`, `LX_ORDS_PASSWORD`, `LX_ORDS_PUERTO` (8080).

> La imagen `-slim` **no sirve**: el instalador de APEX exige XML DB y en `-slim` está `INVALID`
> (`FAIL - Oracle APEX installation requires the Oracle XML Database database component`).

## Instalar (una vez; se puede repetir)

```bash
docker/apex/instalar_apex.sh ~/Downloads/apex_26.2.zip
```

1. Descomprime el zip en `LX_APEX_DIR` si falta.
2. Levanta `lx-oracle` y sube `job_queue_processes` a 20 (APEX usa trabajos en segundo plano).
3. Levanta `lx-ords`: al primer arranque su entrypoint instala ORDS y APEX (`apxsilentins.sql`) en `FREEPDB1`
   (unos 5 minutos) y sirve las imágenes de APEX en `/i/`. Efectos del entrypoint: perfil `DEFAULT` con
   `PASSWORD_LIFE_TIME UNLIMITED` y contraseña aleatoria para `APEX_PUBLIC_USER`.
4. Fija la contraseña del `ADMIN` de la instancia y crea el workspace `LX_MIGRA` con su `ADMIN`.

Log de la instalación de APEX: `docker exec lx-ords cat /tmp/install_logs/apex_install.log`.

## Encender y apagar

```bash
docker compose --env-file .env -f docker/compose.yaml up -d      # lx-oracle + lx-ords
docker compose --env-file .env -f docker/compose.yaml stop       # apagar sin borrar nada
```

**No usar `down -v`**: borra la BD (APP_DATA, APEX y las aplicaciones migradas) y la configuración de ORDS.

## Entrar

- App Builder (solo para mirar; la migración no crea ni cambia nada ahí, todo entra con `apex import`):
  <http://localhost:8080/ords/apex> — workspace `LX_MIGRA`, usuario `ADMIN`, contraseña
  `LX_APEX_ADMIN_PASSWORD`.
- Administración de la instancia: workspace `INTERNAL`, usuario `ADMIN`, misma contraseña.
- Si `localhost:8080` no responde con Colima, abrir el túnel de `context.md` §5 (fila Colima) con `-L 127.0.0.1:8080:127.0.0.1:8080`.

## Levantar la aplicación de un cliente

La fuente es `clientes/<cliente>/apex/aplicacion/` (APEXlang); APEX solo ve lo que se importa. Tras cualquier cambio
en los `.apx` (incluido el nombre o el alias en `application.apx`) hay que volver a importar.

```bash
docker compose --env-file .env -f docker/compose.yaml up -d      # si la BD y ORDS están apagados
set -a; . ./.env; set +a
cd clientes/<cliente>/apex
/Users/3shumac/Documents/apps/oracle/sqlcl/bin/sql "APP_DATA/${LX_APP_DATA_PASSWORD}@localhost:1522/FREEPDB1"
SQL> apex validate -input aplicacion
SQL> apex import -input aplicacion
SQL> select application_id, alias from apex_applications;   -- comprobar el alias importado
```

Abrir `http://localhost:8080/ords/r/lx_migra/<alias en minúsculas>/home` y entrar con una cuenta de la BD
(autenticación `Database Accounts`), por ejemplo `APP_DATA` con `LX_APP_DATA_PASSWORD`.

Ejemplo (verificado el 2026-12-06): carpeta `clientes/formstoreact/apex/`, app 100, alias `FORMSTOAPEX` →
<http://localhost:8080/ords/r/lx_migra/formstoapex/home>.

## SQLcl

```bash
set -a; . ./.env; set +a
/Users/3shumac/Documents/apps/oracle/sqlcl/bin/sql "APP_DATA/${LX_APP_DATA_PASSWORD}@localhost:1522/FREEPDB1"
SQL> apex list
```

Con Java 27, SQLcl imprime avisos `WARNING: Final field fd ... mutated reflectively`: son inofensivos.
Comandos de APEXlang que trae esta versión (`help apex`): `apex export -applicationid <id> -exptype APEXLANG`,
`apex validate -input <dir|zip|.apx>`, `apex import -input <dir|zip|.apx> [-id <id>]`. Su funcionamiento real se
verifica en el paso 11, tarea 2.
