# Importar el volcado de BD de un cliente a la BD local

Para confirmar tipos y longitudes de columnas (y la restricción `tabla_existe` de `clasificar`) con la BD real del
cliente cuando solo se tiene un volcado `.dmp`. **Los datos del cliente quedan solo en la Mac**: el volcado vive en
`clientes/<c>/` (fuera de git), se importa al contenedor `lx-oracle` y nunca se copia a fixtures, docs ni salidas.

## 1. Identificar el volcado (sin importar)

```bash
head -c 64 clientes/<c>/<ruta>/<volcado>.dmp | xxd
```

- `EXPORT:Vxx.xx.xx` en la cabecera → `exp` clásico (se importa con `imp`). La siguiente línea es `D<usuario>`
  y luego `RUSERS` (export por usuario), `RENTIRE` (full) o `RTABLES`.
- Sin esa cabecera → Data Pump (`impdp ... SQLFILE=` para ver el contenido).
- El `.log` del export, si está, dice versión de la BD origen, juego de caracteres y filas por tabla.

La imagen `gvenzl/oracle-free:23` completa trae `imp`, `impdp`, `exp` y `expdp` en `$ORACLE_HOME/bin`.

```bash
docker start lx-oracle        # tras `colima start`
docker exec lx-oracle mkdir -p /opt/oracle/oradata/lx_import
docker cp clientes/<c>/<ruta>/<volcado>.dmp lx-oracle:/opt/oracle/oradata/lx_import/cliente.dmp
docker exec lx-oracle bash -c 'cd /opt/oracle/oradata/lx_import && \
  imp "system/$ORACLE_PASSWORD@localhost:1521/FREEPDB1" file=cliente.dmp full=y show=y log=show.log'
```

En `show.log`: el `TABLESPACE "..."` de los `CREATE TABLE` (las líneas se cortan a 80 columnas: contar el nombre
completo) y los usuarios de `FROMUSER`.

## 2. Espacio

- Disco del volumen de datos: `docker exec lx-oracle df -h /opt/oracle/oradata`.
- Oracle Free limita a 12 GB los datos de usuario: `select tablespace_name, sum(bytes)/1024/1024 from dba_segments
  group by tablespace_name`. Los `STORAGE (INITIAL ...)` del export reservan extensiones: el espacio usado puede ser
  varias veces el tamaño del `.dmp`.

## 3. Importar

Contraseña nueva en `.env` (`LX_LR_PASSWORD` o la que corresponda; `.env.example` la lista sin valor). Se crea el
tablespace con **el mismo nombre** que usa el export (así `imp` no cae al tablespace por defecto) y el usuario
original si no choca con ninguno existente (si choca: `touser=<PREFIJO>_<USUARIO>`).

```sql
create tablespace <TABLESPACE> datafile '/opt/oracle/oradata/FREE/FREEPDB1/<tablespace>01.dbf'
  size 200M autoextend on next 100M maxsize 8G;
create user <USUARIO> identified by "<de .env>" default tablespace <TABLESPACE> quota unlimited on <TABLESPACE>;
grant create session, create table, create view, create sequence, create procedure, create trigger,
  create type, create synonym to <USUARIO>;
```

```bash
docker exec lx-oracle bash -c 'cd /opt/oracle/oradata/lx_import && NLS_LANG=AMERICAN_AMERICA.AL32UTF8 \
  imp "system/$ORACLE_PASSWORD@localhost:1521/FREEPDB1" file=cliente.dmp fromuser=<USUARIO> touser=<USUARIO> \
  log=imp.log statistics=none'
grep -oE "^(IMP|ORA)-[0-9]+" imp.log | sort | uniq -c   # errores (no detienen el import)
```

Errores esperables: `ORA-12899` (filas con acentos que crecen al pasar de un juego de 1 byte a AL32UTF8 con
semántica BYTE: se pierden esas filas, no la estructura), `ORA-04042/04043` (grants o compilaciones de objetos que
no se crearon), `ORA-02298` (FK que no valida con los datos del volcado: queda deshabilitada), `IMP-00041`
(objetos compilados con errores).

## 4. Extraer y regenerar

`LX_LECTOR` ya lee el diccionario (`SELECT ANY DICTIONARY`): no necesita grants sobre el esquema nuevo.

```bash
set -a; . ./.env; set +a
.venv/bin/legacy-extractor db-extraer --salida clientes/<c>/convertidos/bd --esquemas <USUARIO>
# armar_entrada.sh del cliente debe incluir bd/*.lxbd.json; luego todo --modulos, clasificar, planificar, generar
```

`planificar` marca cada campo con `tipo_verificado` (`coincide`, `difiere`, `columna_no_existe`, `sin_bd`) y guarda
la columna en `bd`; `generar` usa el tipo de la BD y la menor de las dos longitudes.

## 5. Quitarlo

```sql
drop user <USUARIO> cascade;
drop tablespace <TABLESPACE> including contents and datafiles;
```

y `docker exec lx-oracle rm -rf /opt/oracle/oradata/lx_import`.
