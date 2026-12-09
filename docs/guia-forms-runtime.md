# Guía: ver la cafetería corriendo en Oracle Forms (el "antes")

Objetivo: ejecutar los 6 formularios de la cafetería (`MAIN_MENU`, `ORDERS`, `categories_form`,
`customers_form`, `employees_form`, `product_form`) en Oracle Forms 12.2.1.4 real, con los datos de
`APP_DATA`, para grabar videos y sacar capturas de cómo era el sistema antes de migrarlo.

Estado: **ejecutada de punta a punta el 2026-12-05 y corregida con lo que se encontró** (notas
"Verificado 2026-12-05"). Lo que sigue marcado `SUPUESTO:` no se ha comprobado en esta VM. Se basa en la receta probada en EC2 de
`../sample-oracleforms-to-angular-main/docs/FORMS_BEFORE_ENV.md` y `scripts/forms-setup.sh`,
adaptada a la VM de UTM y a la BD de la Mac.

---

## 0. Cómo leer esta guía

Cada bloque de comandos indica **dónde** se ejecuta:

| Etiqueta | Dónde | Cómo se entra |
|---|---|---|
| **[MAC]** | Terminal de la Mac, en `~/Documents/apps/oracle/legacy-extractor` | abrir Terminal y `cd` a esa carpeta |
| **[VM · builder]** | VM, usuario `oracle`, entorno normal (el del Forms Builder que ya usas para convertir) | `ssh forms-vm-oracle` |
| **[VM · runtime]** | VM, usuario `oracle`, entorno **aislado** del runtime nuevo (paso 3) | `ssh forms-vm-oracle` y luego `lxrt` (ver paso 3.3) |
| **[VM · mario]** | VM, usuario `mario` (el único con `sudo`) | `ssh forms-vm` |

Por qué dos entornos en la VM: el Builder actual vive en `/u01/app/oracle/product/fmw` y su
`~/.bashrc` fija `ORACLE_HOME`, `FORMS_BUILDER_HOME` y `NLS_LANG` para él. El runtime nuevo va en
**otro** Oracle Home (`/u01/app/oracle/product/fmw_runtime`). Si se mezclan las variables, las
herramientas de uno cargan las librerías del otro. El Builder **no se toca**: `convertir.sh`
seguirá funcionando igual.

### Arquitectura final

```
 Mac (arm64)                                         VM forms-vm (x86_64, 192.168.64.3)
 ┌──────────────────────────────────────┐            ┌─────────────────────────────────────────┐
 │ Colima/Docker                        │            │ /u01/app/oracle/product/fmw_runtime     │
 │  lx-oracle      :1522  APP_DATA  ◄───┼── SQL*Net ─┤   WebLogic 12.2.1.4                     │
 │  (datos de la cafetería)             │            │   AdminServer :7001                     │
 │  lx-formsrepo   :1523  RCU/OPSS  ◄───┼── JDBC ────┤   WLS_FORMS   :9001  (frmservlet+frmweb)│
 │  (repositorio de WebLogic, nuevo)    │            │   .fmx en /u01/lx-runtime/app           │
 │                                      │            └─────────────────────▲───────────────────┘
 │ java -jar frmsal.jar  ── túnel SSH localhost:9001 ────────────────────┘
 │ (ventana de Forms → se graba con Cmd+Shift+5)                         │
 └──────────────────────────────────────┘
```

### Qué necesitas antes de empezar

- Cuenta de Oracle (gratuita) para descargar 1 archivo de edelivery (paso 1).
- Licencia: edelivery descarga con sus propios términos (no la licencia OTN de las páginas
  públicas). Si los videos se van a mostrar a clientes, confirma que tu uso entra en esa licencia
  o en la que tenga tu empresa.
- Espacio: la VM tiene 28 GB libres; la instalación usa unos 6–8 GB (SUPUESTO). La Mac necesita
  unos 10 GB más para el contenedor del repositorio.
- Tiempo: la VM **emula** x86_64, así que todo va lento. Cuenta con medio día (SUPUESTO: cada
  instalador 30–60 min, RCU 15–30 min, el primer arranque de WebLogic 10–20 min).
- La VM encendida y la Mac con Colima corriendo durante todo el proceso.

### Lo que ya está verificado (2026-12-05)

- La VM ya tiene el instalador de Forms (`/u01/instaladores/fmw_12.2.1.4.0_fr_linux64.bin` + `Disk2/`)
  y el JDK 8u202 (`/u01/app/oracle/product/jdk8`). **Falta solo el de Infrastructure.**
- La VM llega a la BD de la Mac: `192.168.64.1:1522` respondió desde la VM.
- `lx-oracle` tiene los datos de la cafetería en `APP_DATA`: 100 órdenes, 11 productos,
  21 clientes, más los paquetes `PKG_ORDERS` y `PKG_PRICING` que usan los triggers de `ORDERS`.
- El usuario `oracle` de la VM **no** tiene `sudo`; `mario` sí (con contraseña).
- **`MAIN_MENU` llama a los demás formularios con rutas de Windows** (`CALL_FORM('D:\dp_project\ORDERS.fmx')`,
  igual para los otros 4). En Linux esas rutas no existen, así que el paso 10 hace una **copia
  de demostración** de `MAIN_MENU` con esas rutas quitadas. Es el único cambio a los formularios y
  solo afecta a esa copia.

---

## 1. Descargar Oracle Fusion Middleware Infrastructure 12.2.1.4 — [MAC]

1. Entra a **https://edelivery.oracle.com** (Oracle Software Delivery Cloud) con tu cuenta de Oracle.
   La versión 12.2.1.4 ya no está en las páginas públicas de descarga de oracle.com, que solo
   ofrecen 14.1.x/15.x. Revisa la licencia que aceptas en edelivery.
2. Busca `Oracle Fusion Middleware Infrastructure`, elige **12.2.1.4.0** y la plataforma
   **Linux x86-64** (la arquitectura de la VM, no la de la Mac).
3. En la lista de archivos marca **solo `V983368-01.zip`** ("Oracle Fusion Middleware 12c
   (12.2.1.4.0) Infrastructure, 1.5 GB"). **No** bajes `V983357-01` (Oracle VM Virtual Appliance,
   2.8 GB): es una máquina virtual completa y aquí no sirve.
4. Haz clic en el nombre del archivo para bajarlo con el navegador a `~/Downloads`.
5. Compara su SHA-256 con el que muestra **View Digest Details** en edelivery:

```bash
# [MAC]
shasum -a 256 ~/Downloads/V983368-01.zip
```

6. Cópialo a la VM y comprueba que llegó entero (mismo tamaño en ambos lados):

```bash
# [MAC]
scp ~/Downloads/V983368-01.zip forms-vm-oracle:/u01/instaladores/
ls -l ~/Downloads/V983368-01.zip
ssh forms-vm-oracle 'ls -l /u01/instaladores/V983368-01.zip'
```

---

## 2. Base de datos del repositorio de WebLogic — [MAC]

Un dominio de Forms 12c necesita esquemas de repositorio (RCU: OPSS, STB, MDS…) en una BD Oracle.
Se crea un **contenedor nuevo y separado**, `lx-formsrepo`, para no mezclarlo con `lx-oracle`.

> **Importante:** el dominio de WebLogic queda atado a este repositorio. Si borras el contenedor o
> su volumen (`docker rm -v`, `docker volume rm lx-formsrepo-data`), el dominio **no vuelve a
> arrancar** y hay que repetir los pasos 6 a 9. `lx-oracle` sí puedes recrearlo cuando quieras.

### 2.1 Contraseña del repositorio

Agrega una línea al `.env` del proyecto (fuera de git). Usa solo letras, números y `_`, y que
empiece por letra (las contraseñas con `@`, `/` o `"` rompen las cadenas de conexión de Oracle):

```bash
# [MAC] — edita .env con tu editor y agrega:
LX_FORMSREPO_PASSWORD=<elige_una>
```

### 2.2 Crear el contenedor

Se usa la imagen **completa** `gvenzl/oracle-free:23` (no la `-slim` de `lx-oracle`). SUPUESTO:
la versión slim quita componentes de la BD que RCU podría necesitar.

```bash
# [MAC]
set -a; source .env; set +a
docker run -d --name lx-formsrepo --restart unless-stopped \
  -p 1523:1521 \
  -e ORACLE_PASSWORD="$LX_FORMSREPO_PASSWORD" \
  -v lx-formsrepo-data:/opt/oracle/oradata \
  gvenzl/oracle-free:23
docker logs -f lx-formsrepo      # espera "DATABASE IS READY TO USE!" y sal con Ctrl+C
```

### 2.3 Comprobar que la VM la ve

```bash
# [MAC]
ssh forms-vm-oracle 'timeout 5 bash -c "</dev/tcp/192.168.64.1/1523" && echo OK_1523 || echo NO_1523'
ssh forms-vm-oracle 'timeout 5 bash -c "</dev/tcp/192.168.64.1/1522" && echo OK_1522 || echo NO_1522'
```

Las dos deben decir `OK_…`. Si alguna dice `NO_…`:

- Mira si macOS mostró un aviso del firewall y acéptalo.
- El reenvío de puertos de Colima puede estar caído (`context.md` §5). Abre un túnel que escuche
  en todas las interfaces, en una terminal aparte que quede abierta (cambia `1523` por `1522` si
  es ese el que falla):

```bash
# [MAC] — el puerto SSH de Lima sale de ~/.colima/_lima/colima/ssh.config (línea Port)
ssh -F /dev/null -o IdentityFile=~/.colima/_lima/_config/user -o User=lima \
  -p <puerto> -L 0.0.0.0:1523:127.0.0.1:1523 -N 127.0.0.1
```

---

## 3. Preparar el entorno aislado del runtime — [VM · builder]

### 3.1 Carpetas

```bash
# [VM · builder]  (ssh forms-vm-oracle)
mkdir -p /u01/lx-runtime/app /u01/lx-runtime/trabajo
```

| Carpeta | Para qué |
|---|---|
| `/u01/app/oracle/product/fmw_runtime` | Oracle Home nuevo (lo crea el instalador; no lo crees a mano) |
| `/u01/app/oracle/config/domains/forms_domain` | dominio de WebLogic (lo crea el paso 7) |
| `/u01/lx-runtime/app` | los `.fmx` compilados que sirve Forms |
| `/u01/lx-runtime/trabajo` | copias de los `.fmb` para compilar |

### 3.2 Archivo de secretos (solo en la VM)

```bash
# [VM · builder]
umask 077
vi /u01/lx-runtime/secretos.env
```

Contenido (reemplaza los `<…>`; mismas reglas de contraseña que en el paso 2.1):

```bash
REPO_DB_PASSWORD='<el mismo valor de LX_FORMSREPO_PASSWORD de la Mac>'
RCU_SCHEMA_PASSWORD='<nueva: contraseña de los esquemas FORMS_*>'
WLS_ADMIN_PASSWORD='<nueva: mínimo 8 caracteres y al menos un número>'
APP_DB_PASSWORD='ChangeMe_2026'
```

`ChangeMe_2026` es la contraseña de `APP_DATA` que crea la semilla pública de AWS
(`infrastructure/seed-sql/app_data_packages.sql`) en `lx-oracle`. Comprueba los permisos:

```bash
# [VM · builder]
ls -l /u01/lx-runtime/secretos.env     # debe decir -rw------- oracle
```

### 3.3 Archivo de entorno y atajo `lxrt`

```bash
# [VM · builder]
cat > /u01/lx-runtime/env.sh <<'EOF'
# Entorno del runtime de Forms. No mezclar con el del Builder (~/.bashrc).
export JAVA_HOME=/u01/app/oracle/product/jdk8
# La VM emula x86_64: Java se cae (SIGSEGV/SIGILL) en código compilado por C1. Sin AVX y sin
# C1 (solo C2) WebLogic arranca. Verificado 2026-12-05.
export _JAVA_OPTIONS="-XX:UseAVX=0 -XX:-TieredCompilation"
export MW_HOME=/u01/app/oracle/product/fmw_runtime
export ORACLE_HOME=$MW_HOME
export DOMAIN_HOME=/u01/app/oracle/config/domains/forms_domain
export FORMS_INSTANCE=$DOMAIN_HOME/config/fmwconfig/components/FORMS/forms1
export TNS_ADMIN=$DOMAIN_HOME/config/fmwconfig
export LX_APP=/u01/lx-runtime/app
export TERM=vt220 ORACLE_TERM=vt220
export NLS_LANG=AMERICAN_AMERICA.AL32UTF8
export LC_ALL=C.UTF-8
export PATH=$MW_HOME/bin:$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset FORMS_BUILDER_HOME
set -a; . /u01/lx-runtime/secretos.env; set +a
PS1='[forms-runtime] \w$ '
cd /u01/lx-runtime
EOF
echo "alias lxrt='env -i HOME=\$HOME USER=\$USER bash --noprofile --rcfile /u01/lx-runtime/env.sh'" >> ~/.bashrc
```

Desde ahora, **[VM · runtime]** significa: `ssh forms-vm-oracle` y después escribir `lxrt`. El
prompt cambia a `[forms-runtime] /u01/lx-runtime$`. Para volver al entorno del Builder, `exit`.

Pruébalo:

```bash
# [VM · builder]
source ~/.bashrc
lxrt
echo $ORACLE_HOME $NLS_LANG      # /u01/app/oracle/product/fmw_runtime AMERICAN_AMERICA.AL32UTF8
exit
```

---

## 4. Instalar Infrastructure — [VM · runtime]

```bash
# [VM · runtime]
cd /u01/instaladores
unzip -q V983368-01.zip fmw_12.2.1.4.0_infrastructure.jar   # solo el .jar: el readme ya existe y unzip preguntaría
ls -l fmw_12.2.1.4.0_infrastructure.jar                      # unos 1,6 GB

cat > /u01/lx-runtime/infra.rsp <<'EOF'
[ENGINE]
Response File Version=1.0.0.0.0
[GENERIC]
ORACLE_HOME=/u01/app/oracle/product/fmw_runtime
INSTALL_TYPE=Fusion Middleware Infrastructure
DECLINE_SECURITY_UPDATES=true
SECURITY_UPDATES_VIA_MYORACLESUPPORT=false
EOF

java -jar fmw_12.2.1.4.0_infrastructure.jar -silent \
  -responseFile /u01/lx-runtime/infra.rsp \
  -invPtrLoc /u01/app/oracle/oraInst.loc
```

Debe terminar con `The installation of Oracle Fusion Middleware 12c Infrastructure 12.2.1.4.0 completed successfully.`
Compruébalo:

```bash
# [VM · runtime]
ls $MW_HOME/wlserver $MW_HOME/oracle_common/bin/rcu $MW_HOME/oracle_common/common/bin/wlst.sh
```

Verificado 2026-12-05: terminó bien con `_JAVA_OPTIONS=-XX:UseAVX=0` (en
`env.sh`). Sin esa línea la JVM se cae con `SIGSEGV ... java.util.HashMap.putVal` y `EXIT=134`:
la CPU emulada anuncia AVX/AVX2 y el JIT de Java 8 falla sobre ellas. Cada `java` imprime
`Picked up _JAVA_OPTIONS: -XX:UseAVX=0`; es normal.

Si falla:

- **Falta un paquete del sistema** (la verificación de requisitos nombra un `.rpm`): instálalo
  desde **[VM · mario]** con `sudo dnf install -y <paquete>` y repite el `java -jar`.
- **Rechaza la versión del JDK** (SUPUESTO: Oracle certifica 12.2.1.4 con 8u211 o posterior y la
  VM tiene 8u202): primero repite agregando `-ignoreSysPrereqs`. Si aun así falla, descarga un
  JDK 8 más nuevo para Linux x64 y avísame antes de cambiar el de la VM.
- El log está en `/u01/app/oraInventory/logs/` (el más reciente).

---

## 5. Instalar Forms "Forms and Reports Deployment" — [VM · runtime]

Se usa el **mismo instalador** con el que se instaló el Builder, pero con otro tipo de instalación
y en el Oracle Home nuevo, encima de Infrastructure.

```bash
# [VM · runtime]
cat > /u01/lx-runtime/forms.rsp <<'EOF'
[ENGINE]
Response File Version=1.0.0.0.0
[GENERIC]
ORACLE_HOME=/u01/app/oracle/product/fmw_runtime
INSTALL_TYPE=Forms and Reports Deployment
DECLINE_SECURITY_UPDATES=true
SECURITY_UPDATES_VIA_MYORACLESUPPORT=false
EOF

cd /u01/instaladores
./fmw_12.2.1.4.0_fr_linux64.bin -silent \
  -responseFile /u01/lx-runtime/forms.rsp \
  -invPtrLoc /u01/app/oracle/oraInst.loc \
  -jreLoc $JAVA_HOME -ignoreSysPrereqs
```

Verificado 2026-12-05: el instalador acepta `Forms and Reports Deployment`. Sin
`-ignoreSysPrereqs` aborta con `Prereq failed` porque faltan `compat-libcap1` y
`compat-libstdc++-33`, paquetes de OL7 que no existen en Oracle Linux 8.

Compruébalo (lo importante es que ahora existan `frmweb` y `frmsal.jar`, que el Builder no tiene):

```bash
# [VM · runtime]
ls $MW_HOME/bin/frmweb $MW_HOME/bin/frmcmp_batch \
   $MW_HOME/forms/java/frmsal.jar \
   $MW_HOME/forms/common/templates/wls/forms_template.jar
```

---

## 6. Crear los esquemas del repositorio con RCU — [VM · runtime]

```bash
# [VM · runtime]
printf '%s\n%s\n' "$REPO_DB_PASSWORD" "$RCU_SCHEMA_PASSWORD" | \
$MW_HOME/oracle_common/bin/rcu -silent -createRepository \
  -databaseType ORACLE -connectString 192.168.64.1:1523/FREEPDB1 \
  -dbUser SYS -dbRole SYSDBA -schemaPrefix FORMS \
  -component STB -component OPSS -component IAU -component IAU_APPEND \
  -component IAU_VIEWER -component WLS -component MDS \
  -useSamePasswordForAllSchemaUsers true
```

Debe terminar con `Repository Creation Utility - Create : Operation Completed`.

Verificado 2026-12-05: en 12.2.1.4 **no existe** el componente `WLS_RUNTIME` (`RCU-6065`); los
válidos (`rcu -silent -listComponents`) son STB, IAU, IAU_APPEND, IAU_VIEWER, OPSS, UCSUMS, MDS y WLS.
Con esos 7 componentes RCU terminó bien contra `gvenzl/oracle-free:23` (Oracle 23ai): el riesgo
de abajo **no se presentó** y el plan B no hizo falta.

**Riesgo principal de la guía.** SUPUESTO: RCU 12.2.1.4 no está certificado para Oracle 23ai y
puede rechazar la BD (por ejemplo `RCU-6080` o un error de versión). Si pasa:

1. Plan B: repositorio en Oracle XE 21c dentro de la propia VM, con `podman` (ya instalado),
   desde **[VM · runtime]**:

   ```bash
   # [VM · runtime] — descarga ~3 GB y, emulado, tarda en arrancar
   podman run -d --name formsrepo -p 1521:1521 \
     -e ORACLE_PASSWORD="$REPO_DB_PASSWORD" \
     -v formsrepo_data:/opt/oracle/oradata docker.io/gvenzl/oracle-xe:21-slim
   podman logs -f formsrepo     # espera "DATABASE IS READY TO USE!"
   ```

2. Repite el comando de RCU cambiando `-connectString` por `localhost:1521/XEPDB1`.
3. En el paso 7 usa `localhost:1521/XEPDB1` en lugar de `192.168.64.1:1523/FREEPDB1`.
4. Borra el contenedor de la Mac que ya no se usa: **[MAC]** `docker rm -f lx-formsrepo && docker volume rm lx-formsrepo-data`.

Si RCU falla a la mitad, antes de repetirlo borra lo que haya creado:

```bash
# [VM · runtime]
printf '%s\n' "$REPO_DB_PASSWORD" | \
$MW_HOME/oracle_common/bin/rcu -silent -dropRepository \
  -databaseType ORACLE -connectString 192.168.64.1:1523/FREEPDB1 \
  -dbUser SYS -dbRole SYSDBA -schemaPrefix FORMS \
  -component STB -component OPSS -component IAU -component IAU_APPEND \
  -component IAU_VIEWER -component WLS -component MDS
```

---

## 7. Crear el dominio de WebLogic — [VM · runtime]

```bash
# [VM · runtime]
cat > /u01/lx-runtime/crear_dominio.py <<'EOF'
import os
mw = os.environ['MW_HOME']
readTemplate(mw + '/wlserver/common/templates/wls/wls.jar')
addTemplate(mw + '/oracle_common/common/templates/wls/oracle.jrf_template.jar')
addTemplate(mw + '/em/common/templates/wls/oracle.em_wls_template.jar')
addTemplate(mw + '/forms/common/templates/wls/forms_template.jar')
setOption('ServerStartMode', 'dev')
cd('/Security/base_domain/User/weblogic')
cmo.setPassword(os.environ['WLS_ADMIN_PASSWORD'])
cd('/JDBCSystemResource/LocalSvcTblDataSource/JdbcResource/LocalSvcTblDataSource/JDBCDriverParams/NO_NAME_0')
set('URL', 'jdbc:oracle:thin:@//192.168.64.1:1523/FREEPDB1')
set('DriverName', 'oracle.jdbc.OracleDriver')
set('PasswordEncrypted', os.environ['RCU_SCHEMA_PASSWORD'])
cd('Properties/NO_NAME_0/Property/user')
set('Value', 'FORMS_STB')
getDatabaseDefaults()
writeDomain(os.environ['DOMAIN_HOME'])
closeTemplate()
EOF

$MW_HOME/oracle_common/common/bin/wlst.sh /u01/lx-runtime/crear_dominio.py
```

- Si aparece `Error: No domain has been read` al final, **es normal** (lo documenta la receta de
  AWS): el dominio sí se escribió. Compruébalo con `ls $DOMAIN_HOME/bin/startWebLogic.sh`.
- Si usaste el plan B del paso 6, cambia la línea `URL` por `jdbc:oracle:thin:@//localhost:1521/XEPDB1`.

Credenciales para que WebLogic arranque sin preguntar (WebLogic las cifra en el primer arranque):

```bash
# [VM · runtime]
for s in AdminServer WLS_FORMS; do
  mkdir -p $DOMAIN_HOME/servers/$s/security
  printf 'username=weblogic\npassword=%s\n' "$WLS_ADMIN_PASSWORD" \
    > $DOMAIN_HOME/servers/$s/security/boot.properties
done
```

---

## 8. Completar la instancia FORMS — [VM · runtime]

Un dominio creado con plantillas trae la instancia de Forms **incompleta** (receta de AWS):
faltan archivos de configuración y `default.env` apunta a una ruta equivocada.

```bash
# [VM · runtime]
mkdir -p $FORMS_INSTANCE/server
cp -rn $MW_HOME/forms/templates/config/. $FORMS_INSTANCE/server/
```

Verificado 2026-12-05: tras el `cp` hay **una sola** copia de `default.env` y `formsweb.cfg`, en
`$FORMS_INSTANCE/server/`. El `default.env` copiado de la plantilla trae variables sin sustituir
(`%ORACLE_HOME%`, `%JAVA_HOME%`, `%DOMAIN_HOME%`, `%FORMS_INSTANCE%`, `%JRF_COMPONENT_HOME%`) en
líneas **indentadas**. Se sustituyen, se antepone la carpeta de la cafetería al `FORMS_PATH`
existente (lo reutiliza `FORMS_MODULE_PATH=$FORMS_PATH`) y se agrega el juego de caracteres:

```bash
# [VM · runtime]
f=$FORMS_INSTANCE/server/default.env
cp -n $f $f.orig
cp $f.orig $f
sed -i -e "s|%ORACLE_HOME%|$MW_HOME|g" -e "s|%JAVA_HOME%|$JAVA_HOME|g" \
       -e "s|%DOMAIN_HOME%|$DOMAIN_HOME|g" -e "s|%FORMS_INSTANCE%|$FORMS_INSTANCE|g" \
       -e "s|%JRF_COMPONENT_HOME%|$MW_HOME/oracle_common|g" \
       -e "s|^\(\s*FORMS_PATH=\)|\1$LX_APP:|" $f
echo 'NLS_LANG=AMERICAN_AMERICA.AL32UTF8' >> $f
grep -v '^\s*#' $f | grep -c '%[A-Z_]*%'     # debe ser 0
```

En el `CLASSPATH` falta `jlib/ldapjclnt11.jar` (cliente LDAP para SSO); no se usa aquí.

> **Importante (verificado 2026-12-05):** el servlet **no** lee esos archivos de la instancia. En
> el primer arranque de `WLS_FORMS` (paso 11.2) se crean otros en
> `$DOMAIN_HOME/config/fmwconfig/servers/WLS_FORMS/applications/formsapp_12.2.1/config/`, y esos
> son los que usa (el log `servers/WLS_FORMS/logs/formsapp-diagnostic.log` lo dice en
> `configFileName:`). Hasta ajustarlos, el servlet responde `FRM-93131: Cannot find base HTML
> file basejpi.htm`. Ese `default.env` ya trae las rutas sustituidas, pero con
> `components/FORMS/instances/forms1`, que no existe. **Después del paso 11.2** ejecuta:
>
> ```bash
> # [VM · runtime]
> A=$DOMAIN_HOME/config/fmwconfig/servers/WLS_FORMS/applications/formsapp_12.2.1/config
> cp -n $A/default.env $A/default.env.lxorig; cp -n $A/formsweb.cfg $A/formsweb.cfg.lxorig
> sed -i -e "s|components/FORMS/instances/forms1|components/FORMS/forms1|g" \
>        -e "s|^\(\s*FORMS_PATH=\)|\1$LX_APP:|" $A/default.env
> echo 'NLS_LANG=AMERICAN_AMERICA.AL32UTF8' >> $A/default.env
> sed -n '/^\[cafeteria\]/,$p' $FORMS_INSTANCE/server/formsweb.cfg >> $A/formsweb.cfg   # secciones del paso 9.2
> ```
>
> Los archivos de la instancia siguen haciendo falta: las secciones apuntan a sus `base*.htm`.

---

## 9. Conexión a la BD de la cafetería y secciones de `formsweb.cfg` — [VM · runtime]

### 9.1 Alias `APPDB` hacia `lx-oracle` de la Mac

```bash
# [VM · runtime]
grep -q '^APPDB' $TNS_ADMIN/tnsnames.ora 2>/dev/null || cat >> $TNS_ADMIN/tnsnames.ora <<'EOF'
APPDB =
  (DESCRIPTION =
    (ADDRESS = (PROTOCOL = TCP)(HOST = 192.168.64.1)(PORT = 1522))
    (CONNECT_DATA = (SERVICE_NAME = FREEPDB1))
  )
EOF
cat $TNS_ADMIN/tnsnames.ora
```

### 9.2 Una sección por formulario

Cada sección es una forma de abrir la aplicación: `cafeteria` abre el menú principal y las demás
abren un formulario directamente (útil para grabar cada pantalla por separado). No se guarda la
contraseña en el archivo: Forms pide usuario y contraseña al abrir.

```bash
# [VM · runtime]
for cfg in $(find $DOMAIN_HOME -name formsweb.cfg); do
  cp -n "$cfg" "$cfg.orig"
  for par in cafeteria:MAIN_MENU orders:ORDERS categorias:categories_form \
             clientes:customers_form empleados:employees_form productos:product_form; do
    sec=${par%%:*}; frm=${par#*:}
    grep -q "^\[$sec\]" "$cfg" && continue
    cat >> "$cfg" <<EOF

[$sec]
form=$frm.fmx
baseHTML=$FORMS_INSTANCE/server/base.htm
baseHTMLjpi=$FORMS_INSTANCE/server/basejpi.htm
baseSAAfile=$FORMS_INSTANCE/server/basesaa.txt
term=$MW_HOME/forms/templates/resource/US/fmrweb_utf8.res
EOF
  done
  echo "secciones agregadas: $cfg"
done
```

Las rutas van **absolutas** a propósito: con rutas relativas aparecen `FRM-93131` y `FRM-93136`
(receta de AWS). Comprueba que esos archivos existen:

```bash
# [VM · runtime]
ls $FORMS_INSTANCE/server/base.htm $FORMS_INSTANCE/server/basejpi.htm \
   $FORMS_INSTANCE/server/basesaa.txt $MW_HOME/forms/templates/resource/US/fmrweb_utf8.res
```

Si alguno no existe, búscalo con `find $DOMAIN_HOME $MW_HOME/forms -name basesaa.txt` (u otro
nombre) y corrige la ruta en las secciones.

Verificado 2026-12-05: un dominio creado con plantillas **no** deja `fmrweb.res` en
`$MW_HOME/forms/`; solo existe en `forms/templates/resource/<idioma>/`. Se usa la variante
`_utf8` del inglés (`US`). SUPUESTO: es la que corresponde a `NLS_LANG=...AL32UTF8`; si las teclas
de función no responden en FSAL, prueba con `US/fmrweb.res`.

---

## 10. Preparar y compilar los formularios

### 10.1 Copias de trabajo — [VM · builder]

Los `.fmb` originales están en `/u01/lx/fuentes` (copiados en el ejercicio de
`guia-prueba-local.md`). Se trabaja siempre sobre copias.

```bash
# [VM · builder]  (ssh forms-vm-oracle, SIN lxrt)
cd /u01/lx-runtime/trabajo
for f in ORDERS categories_form customers_form employees_form product_form; do
  cp /u01/lx/fuentes/$f.fmb .
done
cp /u01/lx/convertidos/MAIN_MENU_fmb.xml .
ls -l
```

### 10.2 Copia de demostración de `MAIN_MENU` sin rutas de Windows — [VM · builder]

Se usa el XML que ya generó frmf2xml, se quitan las rutas `D:\dp_project\` y se vuelve a binario con
`frmxml2f` (del Builder, por eso este paso va en **[VM · builder]**):

```bash
# [VM · builder]
cd /u01/lx-runtime/trabajo
grep -c 'D:\\dp_project\\' MAIN_MENU_fmb.xml          # debe ser mayor que 0
sed -i 's/D:\\dp_project\\//g' MAIN_MENU_fmb.xml
grep -c 'dp_project' MAIN_MENU_fmb.xml                # debe ser 0
grep -o -E "CALL_FORM\([^)]*\)" MAIN_MENU_fmb.xml     # debe mostrar CALL_FORM('ORDERS.fmx'), etc.
LC_ALL=C.UTF-8 NLS_LANG=AMERICAN_AMERICA.AL32UTF8 frmxml2f.sh OVERWRITE=YES MAIN_MENU_fmb.xml
ls -l MAIN_MENU.fmb
```

Verificado 2026-12-05: `frmxml2f` escribe `MAIN_MENU.fmb` y los textos árabes de los botones
se conservan en el XML de entrada (UTF-8).

Opcional (hecho el 2026-12-05): traducir al inglés los 6 botones del menú, que son los únicos
textos en árabe de los 6 formularios. Se hace en el mismo XML antes del `frmxml2f` (queda copia en
`MAIN_MENU_fmb.arabe.xml`):

```bash
# [VM · builder]
cp -n MAIN_MENU_fmb.xml MAIN_MENU_fmb.arabe.xml
LC_ALL=C.UTF-8 sed -i -e 's/Label="شاشة العملاء"/Label="Customers"/' -e 's/Label="الاصناف"/Label="Categories"/' \
  -e 's/Label="شاشة الموظفين"/Label="Employees"/' -e 's/Label="المنتجات"/Label="Products"/' \
  -e 's/Label="خروج"/Label="Exit"/' -e 's/Label="الاوردرات"/Label="Orders"/' MAIN_MENU_fmb.xml
```

Esto (rutas y, si se aplica, textos del menú) es lo **único** que cambia respecto al sistema
original. Si muestras los videos, conviene decirlo.

### 10.3 Compilar a `.fmx` — [VM · runtime]

Compilar valida cada trigger contra `APP_DATA` real (los paquetes `PKG_ORDERS` y `PKG_PRICING`
deben existir; existen en `lx-oracle`). `lx-oracle` tiene que estar levantado en la Mac.

```bash
# [VM · runtime]   (ssh forms-vm-oracle y luego lxrt)
cd /u01/lx-runtime/trabajo
for f in *.fmb; do
  n=${f%.fmb}
  frmcmp_batch module=$f userid=APP_DATA/$APP_DB_PASSWORD@APPDB \
    module_type=form compile_all=yes batch=yes output_file=$LX_APP/$n.fmx </dev/null > $n.log 2>&1
  if [ -f $LX_APP/$n.fmx ]; then echo "OK    $n"; else echo "FALLA $n  (mira $n.err y $n.log)"; fi
done
ls -l $LX_APP
```

Deben salir los 6 con `OK` (verificado 2026-12-05: los 6 compilan sin avisos).

- Salen los 6 con `FALLA` y los `.log` vacíos: casi siempre es `ORA-01017` (contraseña). Con
  `batch=yes` el error no queda en el log; repite uno con `batch=no` para verlo.
  `APP_DB_PASSWORD` en `secretos.env` debe ser exactamente `ChangeMe_2026`.
- `FRM-91500`: faltan `FORMS_INSTANCE` o `TERM`. Asegúrate de estar en `lxrt` (el prompt dice
  `[forms-runtime]`).
- `ORA-12541` / `ORA-12170`: la VM no llega a `192.168.64.1:1522`; vuelve al paso 2.3.
- Errores de compilación de un trigger (`FRM-18xxx`, `PLS-…`): están en `<nombre>.err`. Pásamelos
  y los revisamos; puede faltar un objeto en `APP_DATA`.
- `compile_all=yes` reescribe la **copia** de trabajo. Por eso no se compila nunca sobre
  `/u01/lx/fuentes`.

---

## 11. Arrancar WebLogic y Forms — [VM · runtime]

Antes de arrancar, en la Mac deben estar arriba `lx-oracle` y `lx-formsrepo` (`docker ps`).

### 11.1 AdminServer (el primer arranque es el más lento)

```bash
# [VM · runtime]
nohup $DOMAIN_HOME/bin/startWebLogic.sh > $DOMAIN_HOME/admin.out 2>&1 &
tail -f $DOMAIN_HOME/admin.out
```

Espera la línea `<Server state changed to RUNNING.>` y sal del `tail` con Ctrl+C (el servidor
sigue corriendo).

### 11.2 Servidor de Forms `WLS_FORMS`

```bash
# [VM · runtime]
nohup $DOMAIN_HOME/bin/startManagedWebLogic.sh WLS_FORMS http://localhost:7001 \
  > $DOMAIN_HOME/wls_forms.out 2>&1 &
tail -f $DOMAIN_HOME/wls_forms.out      # otra vez hasta "RUNNING", luego Ctrl+C
```

### 11.3 Comprobar el servlet

```bash
# [VM · runtime]
curl -s -o /dev/null -w '%{http_code}\n' 'http://localhost:9001/forms/frmservlet?config=cafeteria'
```

Debe dar `200`. Los servidores siguen corriendo aunque cierres la sesión SSH (por el `nohup`).

---

## 12. Abrir la cafetería desde la Mac — [MAC]

### 12.1 Traer el lanzador de Forms (FSAL)

`frmsal.jar` es el cliente oficial de Forms 12c: una aplicación Java que abre los formularios en su
propia ventana, sin navegador. Debe ser el **de la misma instalación** del servidor.

```bash
# [MAC]
mkdir -p ~/forms-cliente
scp forms-vm-oracle:/u01/app/oracle/product/fmw_runtime/forms/java/frmsal.jar ~/forms-cliente/
```

### 12.2 Túnel al puerto de Forms

En una terminal aparte, que **queda abierta** mientras grabas (así no hay que abrir el firewall de
la VM):

```bash
# [MAC] — terminal 2
ssh -N -L 9001:localhost:9001 forms-vm-oracle
```

### 12.3 Lanzar

FSAL necesita **Java 8** (verificado 2026-12-05: con OpenJDK 27 falla con
`NoClassDefFoundError: java/applet/AppletStub`, porque Java 27 ya no trae la API de applets).
Se usa Zulu 8 para Apple Silicon, descomprimido en `~/forms-cliente` sin instalar nada ni usar
`sudo` (el `brew install --cask` pide la contraseña y no funciona desde Claude Code; Temurin 8 no
tiene versión arm64 para Mac):

```bash
# [MAC] — una sola vez; compara el SHA-256 con el de https://www.azul.com/downloads/
cd ~/forms-cliente
curl -LO https://cdn.azul.com/zulu/bin/zulu8.98.0.201-ca-jdk8.0.514-macosx_aarch64.tar.gz
shasum -a 256 zulu8.98.0.201-ca-jdk8.0.514-macosx_aarch64.tar.gz   # 792935f7…b330b298
tar -xzf zulu8.98.0.201-ca-jdk8.0.514-macosx_aarch64.tar.gz
```

```bash
# [MAC] — terminal 1
~/forms-cliente/zulu8.98.0.201-ca-jdk8.0.514-macosx_aarch64/Contents/Home/bin/java \
  -jar ~/forms-cliente/frmsal.jar -url "http://localhost:9001/forms/frmservlet?config=cafeteria"
```

En la ventana de conexión de Forms:

| Campo | Valor |
|---|---|
| Usuario | `app_data` |
| Contraseña | `ChangeMe_2026` |
| Base de datos | `APPDB` |

Para abrir un formulario suelto cambia `config=` por `orders`, `categorias`, `clientes`,
`empleados` o `productos`.

Atajo: `~/forms-cliente/abrir.sh [config]` abre el túnel si no está y lanza FSAL con el Java 8
(sin argumento abre `cafeteria`).

---

## 13. Grabar videos y sacar capturas — [MAC]

- **Video:** `Cmd+Shift+5` → "Grabar parte seleccionada" → encuadra la ventana de Forms →
  Opciones → micrófono si vas a narrar → Grabar. Para detener, el botón en la barra de menús. El
  `.mov` queda en el Escritorio.
- **Captura de una ventana:** `Cmd+Shift+4`, luego barra espaciadora y clic en la ventana.
- **Teclas de Forms útiles para la demo** (en la Mac puede hacer falta `Fn` con las F):
  - `F7`: entrar en modo consulta.
  - `F8`: ejecutar la consulta (sin criterios trae todo).
  - `Ctrl+K`: muestra el mapa de teclas real de esta instalación. Grábalo una vez: es el
    "manual" del sistema legado.
- **Guion sugerido:**
  1. Menú principal.
  2. `ORDERS`: `F8`, recorrer órdenes y líneas, cambiar un estado para mostrar los mensajes
     `ORA-2000x` en la barra de estado.
  3. Productos, clientes, empleados y categorías: consulta y alta.
  4. Cerrar.
  `../formstoreact/docs/GUION_DEMO.md` tiene el guion del "después", para grabar el mismo
  recorrido en ambos lados.
- **Los datos cambian de verdad:** lo que guardes en Forms se escribe en `APP_DATA` de `lx-oracle`.
  No afecta a las pruebas (`db-extraer` solo lee metadatos), pero si quieres volver a los datos
  iniciales tienes que recrear `lx-oracle` (**[MAC]**
  `docker compose --env-file .env -f docker/compose.yaml down -v && docker compose --env-file .env -f docker/compose.yaml up -d`).
  `lx-formsrepo` **no** se toca.

---

## 14. Apagar y encender todo

Qué consume recursos y dónde:

| Qué | Dónde | Cómo se apaga |
|---|---|---|
| Ventana de Forms (FSAL) y túnel `:9001` | Mac | cerrar la ventana; `pkill` del túnel |
| `WLS_FORMS` y `AdminServer` (WebLogic) | VM | `/u01/lx-runtime/apagar.sh` |
| La VM `oracle-forms-vm` | Mac (UTM) | `utmctl stop --request` |
| `lx-oracle` y `lx-formsrepo` | Mac (Colima/Docker) | `docker stop` |
| Colima (la máquina Linux donde corre Docker) | Mac | `colima stop` |

**Atajo:** `~/forms-cliente/encender.sh` y `~/forms-cliente/apagar.sh` hacen los pasos de 14.2 y
14.1 en este orden (el de encender también abre el túnel del paso 2.3 si la VM no llega a
`:1522`/`:1523`). Se pueden volver a ejecutar: saltan lo que ya está encendido o apagado. Los
pasos manuales quedan como referencia y para diagnosticar.

**El orden importa.** Al apagar: primero WebLogic, después la VM y al final los contenedores.
Al encender, al revés. WebLogic necesita `lx-formsrepo` (su almacén de seguridad) todo el tiempo
que está corriendo.

**Apagar no borra nada.** Los datos quedan en los volúmenes de Docker y en el disco de la VM.
**No** uses `docker rm -v`, `docker volume rm`, `docker compose down -v` ni `colima delete`: con
`lx-formsrepo-data` borrado el dominio de WebLogic ya no arranca (hay que repetir los pasos 6 a 11).

Los scripts `/u01/lx-runtime/encender.sh` y `apagar.sh` de la VM se ejecutan con el usuario
`oracle`, sin `lxrt` (cargan su propio entorno).

### 14.1 Apagar (unos 5 minutos)

1. **[MAC]** Cierra la ventana de Forms: en el menú de Forms, *Action → Exit*, o cierra la
   ventana. Luego cierra el túnel:

   ```bash
   # [MAC]
   pkill -f 'L 9001:localhost:9001'
   ```

2. **[MAC → VM]** Detén WebLogic (`WLS_FORMS` y luego `AdminServer`). Debe terminar con
   `LISTO: WebLogic apagado`:

   ```bash
   # [MAC]
   ssh forms-vm-oracle /u01/lx-runtime/apagar.sh
   ```

   Usa `stopManagedWebLogic.sh` y `stopWebLogic.sh`, que toman el usuario de `boot.properties`
   (verificado). Si a los 3 minutos un servidor sigue vivo, le envía `SIGTERM`. Tarda unos 3
   minutos. Su salida queda en `$DOMAIN_HOME/stop_*.out`.

3. **[MAC]** Apaga la VM ordenadamente (le pide al Linux de la VM que se apague, como el botón de
   encendido) y comprueba que quedó `stopped`:

   ```bash
   # [MAC]
   /Applications/UTM.app/Contents/MacOS/utmctl stop --request oracle-forms-vm
   /Applications/UTM.app/Contents/MacOS/utmctl list      # espera a que diga "stopped"
   ```

   No uses `utmctl stop` sin `--request`: por defecto corta la corriente.
   Alternativa: `ssh -t forms-vm sudo shutdown -h now` (pide la contraseña de `mario`).

4. **[MAC]** Detén los contenedores y Colima. Con esto Docker deja de usar CPU y memoria:

   ```bash
   # [MAC]
   docker stop lx-formsrepo lx-oracle
   colima stop
   ```

   `colima stop` detiene **todos** los contenedores de Colima, no solo estos dos.

5. Si quieres, cierra la aplicación UTM.

### 14.2 Encender (unos 20–25 minutos, casi todo es esperar a WebLogic)

1. **[MAC]** Colima y las dos bases de datos. Espera a que las dos digan que están listas:

   ```bash
   # [MAC]
   colima start
   t=$(date -u +%Y-%m-%dT%H:%M:%SZ)
   docker start lx-oracle lx-formsrepo
   for c in lx-oracle lx-formsrepo; do
     until docker logs --since "$t" $c 2>&1 | grep -q 'DATABASE IS READY TO USE'; do sleep 5; done
     echo "$c lista"
   done
   ```

2. **[MAC]** Enciende la VM y espera a que responda por SSH:

   ```bash
   # [MAC]
   /Applications/UTM.app/Contents/MacOS/utmctl start oracle-forms-vm
   until ssh -o ConnectTimeout=5 forms-vm-oracle true 2>/dev/null; do sleep 10; done; echo "VM lista"
   ```

   (También vale abrir UTM y pulsar ▶ en `oracle-forms-vm`.)

3. **[MAC → VM]** Arranca `AdminServer`, luego `WLS_FORMS`, y comprueba el servlet. Tarda unos
   12–15 minutos y debe terminar con `LISTO: el servlet responde 200`:

   ```bash
   # [MAC]
   ssh forms-vm-oracle /u01/lx-runtime/encender.sh
   ```

   Si dice `La VM no llega a 192.168.64.1:1522` (o `:1523`), el reenvío de puertos de Colima está
   caído: abre el túnel del paso 2.3 en otra terminal y repite el comando.
   Si dice `se detuvo durante el arranque`, mira el log que indica (por ejemplo
   `ssh forms-vm-oracle tail -50 /u01/app/oracle/config/domains/forms_domain/admin.out`).
   Si se corta la sesión SSH, los servidores siguen arrancando; vuelve a ejecutar
   `encender.sh` y esperará a que terminen.

4. **[MAC]** Abre la cafetería (abre el túnel `:9001` si no está):

   ```bash
   # [MAC]
   ~/forms-cliente/abrir.sh              # o: abrir.sh orders | categorias | clientes | empleados | productos
   ```

   Usuario `app_data`, contraseña `ChangeMe_2026`, base de datos `APPDB`.

Verificado 2026-12-05: el apagado 14.1 completo (túnel, `apagar.sh`, `utmctl stop --request`,
`docker stop`, `colima stop`). Del encendido están verificados los comandos de arranque por
separado (pasos 11 y 12). El encendido 14.2 completo se verificó con `~/forms-cliente/encender.sh`
desde todo apagado (termina con `LISTO: el servlet responde 200`). `~/forms-cliente/apagar.sh` aún no se
ha ejecutado.

---

## 15. Problemas frecuentes

| Síntoma | Causa / solución |
|---|---|
| Java se cae con `SIGSEGV`/`SIGILL` (`EXIT=134`, `hs_err_pid*.log`) | Falta `_JAVA_OPTIONS="-XX:UseAVX=0 -XX:-TieredCompilation"`: trabaja dentro de `lxrt` (paso 3.3). Si aun así se cae, prueba `-Xint` (muy lento) |
| `FRM-91500` al compilar | Falta `FORMS_INSTANCE` o `TERM`: compila dentro de `lxrt` |
| `FRM-93131: Cannot find base HTML file` | `baseHTML`/`baseHTMLjpi` deben ser rutas absolutas (paso 9.2) |
| `FRM-93136` (solo con FSAL) | Falta `baseSAAfile` con ruta absoluta en la sección |
| Error de Oracle*Terminal que menciona `fmrweb` | Falta `term=$MW_HOME/forms/templates/resource/US/fmrweb_utf8.res` en la sección |
| 404 del servlet o faltan archivos de la instancia | Instancia FORMS incompleta: repite el paso 8 |
| `FRM-40010: Cannot read form ORDERS.fmx` al pulsar un botón del menú | El `.fmx` no está en `FORMS_PATH`: revisa `default.env` (paso 8) y `ls $LX_APP`. SUPUESTO: si persiste, quita también `.fmx` de los `CALL_FORM` en el paso 10.2 |
| `ORA-12541` / `ORA-12170` al conectar | La VM no llega a la BD de la Mac: paso 2.3 |
| `ORA-01017` al conectar | Usuario/contraseña: `app_data` / `ChangeMe_2026` y base `APPDB` |
| Los cambios en `formsweb.cfg`/`tnsnames.ora` no se ven | Se leen en cada sesión nueva: cierra y vuelve a abrir FSAL. Los cambios en `default.env` exigen reiniciar `WLS_FORMS` |
| Pide la contraseña aunque haya `userid=` | Comportamiento normal de Forms (por eso aquí no se usa `userid=`) |
| AdminServer no arranca (errores JPS/OPSS) | `lx-formsrepo` apagado, o su volumen se borró. Si se borró, recrea desde el paso 6 con un dominio nuevo (`rm -rf $DOMAIN_HOME` antes del paso 7) |
| Textos árabes de `MAIN_MENU` con `?` | SUPUESTO: revisa que `NLS_LANG=AMERICAN_AMERICA.AL32UTF8` quedó en `default.env` y reinicia `WLS_FORMS` |
| FSAL falla con `java/applet/AppletStub` | Estás usando Java 17+; lanza con el Java 8 de `~/forms-cliente` (paso 12.3) |
| `writeDomain` muestra `Error: No domain has been read` | Normal: el dominio sí se escribió |

---

## 16. Deshacer todo

Deja intacto el Builder y la fase `convertir`.

```bash
# [VM · runtime] — primero detener (sección 14)
printf '%s\n' "$REPO_DB_PASSWORD" | $MW_HOME/oracle_common/bin/rcu -silent -dropRepository \
  -databaseType ORACLE -connectString 192.168.64.1:1523/FREEPDB1 -dbUser SYS -dbRole SYSDBA \
  -schemaPrefix FORMS -component STB -component OPSS -component IAU -component IAU_APPEND \
  -component IAU_VIEWER -component WLS -component MDS
exit
```

```bash
# [VM · builder]
rm -rf /u01/app/oracle/config/domains/forms_domain /u01/lx-runtime
/u01/app/oracle/product/fmw_runtime/oui/bin/deinstall.sh -silent    # SUPUESTO: desinstalador de OUI
sed -i '/alias lxrt=/d' ~/.bashrc
```

```bash
# [MAC]
docker rm -f lx-formsrepo && docker volume rm lx-formsrepo-data
rm -rf ~/forms-cliente          # incluye frmsal.jar y el Java 8 (Zulu)
# y quita LX_FORMSREPO_PASSWORD de .env
```
