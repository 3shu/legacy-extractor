# context.md — legacy-extractor

Contexto de trabajo del proyecto: configuración, decisiones tomadas y plan por fases.
Se actualiza al cerrar cada paso. Fecha de inicio: 2026-11-25.

## 1. Objetivo

Herramienta **determinista, sin IA y sin red** que procesa un sistema Oracle Forms/Reports
completo (formularios, menús, librerías, reportes y, opcionalmente, la base de datos) y genera:

1. Modelo canónico JSON versionado (`schema_version`).
2. Documentación en español por módulo, formulario, librería, menú y reporte.
3. Inventario, complejidad, riesgos y manifiestos de migración por módulo funcional
   (entrada para Claude Code al migrar a NestJS + React).
4. El extractor debe soportar XML generados por frmf2xml y rwconverter de Forms/Reports 11g, 12c y 14c. Detecta la versión de cada archivo, documenta las diferencias de formato que encuentres y prueba con muestras de cada versión cuando estén disponibles.

El extractor no migra código. **Desde el paso 11 el proyecto sí migra, mediante skills de IA** (Claude Code), una
por destino: `migrar-apex` (Oracle APEX 26.2, motor en `apex/`) y, más adelante, React + NestJS (`react/`). El
extractor sigue siendo determinista y sin IA; las skills parten de lo que produce. La herramienta es interna: el
cliente solo recibe el resultado. Uso comercial: migración por módulos para aseguradoras (p. ej. Acsel/X).

## 2. Restricciones (no se negocian)

- Sin servicios en la nube ni nada que genere gastos.
- "Sin IA" aplica al **extractor** (`analizar`, `todo`, informes…). Las skills de migración sí usan IA y leen el
  código y los XML del cliente (decisión del usuario 2026-12-05: confidencialidad revertida para la migración,
  bajo NDA; la skill `informe-migracion` sigue leyendo solo `informes/`).
- Nada sale de la máquina: sin red (salvo conexión opcional a la BD del cliente), sin telemetría.
- Credenciales solo por variables de entorno (`.env` está en `.gitignore`).
- Carpetas de clientes (`entrada/`, `salida/`, `clientes/`, `convertidos/`) fuera de git.
- Idempotente (sin marcas de tiempo en el modelo) y reanudable (caché por sha256).
- Un archivo que falla no detiene el proceso: se registra y se continúa.
- Nunca inventar: lo no extraído se marca con `no_extraido` + razón.
- Documentación, mensajes y comentarios en español; nombres de código pueden ir en inglés.
  **Claves del JSON canónico en español** (decisión del paso 0).
- No modificar `../sample-oracleforms-to-angular-main` ni `../formstoreact` (solo lectura).
- Preguntar antes de descargar imágenes/archivos o instalar software.
- No afirmar que algo funciona sin haberlo ejecutado.
- Detenerse al final de cada paso y esperar aprobación.

## 3. Configuración del entorno (Mac)

| Elemento | Valor |
|---|---|
| Equipo | MacBook Pro M4 Pro (arm64), 48 GB, macOS Tahoe 26 |
| Python | venv con `python3.13` (Homebrew). `requires-python >=3.11` |
| Docker | Colima (aarch64, runtime docker) |
| Imagen BD local | `gvenzl/oracle-free:23` **completa** (arm64 nativa; Oracle 23.26). Contenedor `lx-oracle`, volumen `docker_lx-oradata-completa`, puerto 1522 (ver §5, fila Colima). Hasta 2026-12-05 fue `-slim` (volumen viejo `docker_lx-oradata` conservado, copia en `../respaldos/`); se cambió porque APEX exige XML DB |
| APEX local (paso 11) | APEX 26.2.0 en FREEPDB1 de `lx-oracle`; ORDS 26.3.2 en `lx-ords` (`http://localhost:8080/ords/`); workspace `LX_MIGRA` (APP_DATA); SQLcl 26.3.2 en `/Users/3shumac/Documents/apps/oracle/sqlcl/bin/sql`. Guía: `docs/guia-apex-local.md`; instalación: `docker/apex/instalar_apex.sh` |
| Repositorio WebLogic | Contenedor `lx-formsrepo` (`gvenzl/oracle-free:23` completa), volumen `lx-formsrepo-data`, puerto 1523. Fuera de `docker/compose.yaml`; **borrar su volumen rompe el dominio de la VM** (`docs/guia-forms-runtime.md`) |
| VM del usuario | `ssh forms-vm` (192.168.64.3), Oracle Linux 8.9 x86_64 en UTM (emulación), Forms 12.2.1.19 Standalone Forms Builder (12.2.1.4 hasta 2026-12-11). Sin base de datos ni Reports (ver §7) |
| Forms 12.2.1.19 en la VM | Standalone Forms Builder en `/u01/app/oracle/product/fmw19`, JDK 8u513, instancia `/u01/app/oracle/config/forms_builder_19`; `.bashrc` y `.bash_profile` ya la cargan (12.2.1.4 desinstalado el 2026-12-11). Ver `docs/VM_ORACLE_FORMS.md` |
| Acceso de Claude Code a la VM | `ssh forms-vm-oracle` (usuario `oracle`, llave dedicada, sin sudo). Variables de Forms cargadas en `~/.bashrc` |

```bash
cd /Users/3shumac/Documents/apps/oracle/legacy-extractor
python3.13 -m venv .venv                      # entorno aislado
.venv/bin/pip install -e ".[test]"            # instala la herramienta y pytest
.venv/bin/pytest -q                           # pruebas
.venv/bin/legacy-extractor --help             # CLI (alias: lx)
.venv/bin/legacy-extractor esquema            # regenera schema/canonical-<ver>.schema.json
```

Variables de entorno del proyecto (definidas en `.env`, documentadas en `.env.example`):

| Variable | Uso | Valor por defecto |
|---|---|---|
| `LX_MUESTRAS_XML` | Carpeta con XML reales generados por frmf2xml/rwconverter, usados como fixtures principales y golden | `../muestras-xml` (relativa a la raíz del proyecto) |
| `LX_MUESTRAS_BIN` | Binarios reales cuyo XML está en `LX_MUESTRAS_XML` (precisión del extractor heurístico, paso 7) | `../muestras-bin` |
| `LX_DB_USER`, `LX_DB_PASSWORD`, `LX_DB_DSN` | `db-extraer` (si faltan en el entorno se leen de `./.env`). Local: `LX_LECTOR`, `localhost:1522/FREEPDB1` | — |
| `LX_DB_ADMIN_PASSWORD` | Solo la BD local de `docker/compose.yaml` (SYS/SYSTEM) | — |
| `LX_FORMSREPO_PASSWORD` | SYS de `lx-formsrepo` (runtime de Forms, no lo usa la herramienta) | — |

- Las pruebas que usan muestras reales leen `LX_MUESTRAS_XML`; si la carpeta no existe o
  está vacía, se marcan como omitidas (`pytest.skip`) con un mensaje claro, no fallan.
- Rutas relativas se resuelven contra la raíz del proyecto, no contra el directorio actual.
- Ninguna ruta de muestras queda escrita en el código ni en los golden.

Dependencias aprobadas: pydantic, lxml, oracledb (thin), jinja2, PyYAML, pytest.
CLI con argparse (stdlib) en lugar de typer. ANTLR descartado por ahora (ver §6).
Cualquier dependencia nueva requiere aprobación.

- BD de un cliente desde un volcado `.dmp` (2026-12-09): se importa al mismo `lx-oracle` con su tablespace y
  usuario propios; procedimiento en `docs/guia-bd-cliente-local.md`. Datos reales: solo en la Mac, nunca en git,
  fixtures ni salidas. Contraseña en `.env` (`LX_LR_PASSWORD`). Recorrido completo (BD, pipeline, app):
  `docs/guia-levantar-local.md`.

## 4. Arquitectura

```
Fase CONVERTIR (VM x86_64 / servidor del cliente; solo stdlib + Oracle)
  convert/convertir.py  .fmb/.mmb/.olb -> frmf2xml ; .pll -> frmcmp_batch script=YES ;
                        .rdf -> rwconverter dtype=xmlfile ; manifest_conversion.json
Fase ANALIZAR (Mac)
  extractores (misma interfaz Extractor en pipeline.py):
    xml_oficial (alta) | pld (alta) | xml_reportes (alta) | bd (alta) | binario (media/baja)
  -> merge (gana mayor confianza, se registran discrepancias)
  -> analizador PL/SQL (lexer propio) -> riesgos, complejidad, grafo, módulos
  -> salida/: modelo/, grafo/, docs/, migracion/, reporte_ejecucion.json
```

Estructura:

```
legacy-extractor/
  context.md  README.md  pyproject.toml  .gitignore  .env.example
  convert/            convertir.py (stdlib), convertir.sh, convertir.ps1        [paso 2]
  src/legacy_extractor/
    cli.py            subcomandos                                             [paso 1 ✔]
    model.py          modelo canónico pydantic + JSON Schema                  [paso 1 ✔]
    pipeline.py       descubrimiento, caché, registro, resumen               [paso 1 ✔]
    extractors/       forms_xml, pld, reports_xml, db, ros + binario         [pasos 3–7 ✔]
    analysis/riesgos  riesgos por artefacto                                  [paso 6 ✔]
    merge.py          fusión campo a campo con discrepancias                 [paso 7 ✔]
    plsql/            lexer.py, analyzer.py                                  [paso 3]
    analysis/         grafo, complejidad, modulos                            [paso 8 ✔]
    render.py + templates/  docs y manifiestos (jinja2)                      [paso 8 ✔]
    data/             builtins.yaml, complejidad.yaml                        [pasos 3, 8 ✔]
  schema/             canonical-<versión>.schema.json (publicado)
  config/             modulos.ejemplo.yaml                                   [paso 8 ✔]
  docker/             compose.yaml, initdb/01_lx.sh, sql/sinteticos.sql      [paso 6 ✔]
  tests/              unitarias, golden, robustez, rendimiento (generador.py)  [paso 9 ✔]
  docs/               INSTALACION_MACOS, VM_ORACLE_FORMS, GUIA_CLIENTE,
                      MODELO_CANONICO, LIMITACIONES, guia-apex-local         [pasos 9, 11]
  src/.../cobertura.py  ids del formulario/menú vs TRAZABILIDAD.md (CLI `cobertura`)  [paso 11]
  src/.../herencia.py   código heredado de objetos subclasificados          [paso 12a]
  src/.../patrones/     firma.py (plantillas de tokens), catalogo.py (capas, validación), clasificar.py (CLI
                        `clasificar` → <salida>/clasificacion/)               [paso 12b]
  src/.../generacion/   plan.py (CLI `planificar` → <salida>/plan/<FORM>.json), emisores/react.py +
                        plantillas/react/ (CLI `generar --destino react`)       [paso 12c]
  patrones/           catálogo: base/<familia>/<id>.yaml, acselx/..., pruebas/<id>/ (entrada.pls +
                      esperado.json [+ no_coincide.pls]); capa cliente en clientes/<c>/config/patrones/
                      y desactivar.yaml                                       [paso 12b]
  apex/               motor APEX: GUIA_MIGRACION_APEX, referencia/ (equivalencias, convenciones, seguridad,
                      apexlang/ app 900 + LEEME), plantillas/                [paso 11]
  react/              reservado (React + NestJS; referencia ../formstoreact)  [paso 11]
  .claude/skills/     informe-migracion [paso 10], migrar-apex [paso 11]
  docker/apex/        instalar_apex.sh (APEX vía imagen ORDS)                [paso 11]
```

## 5. Herramientas Oracle: hechos verificados y supuestos

Certeza: **A** = documentación oficial Oracle o verificado en la VM; **M** = parcial/terceros;
**S** = supuesto (debe quedar marcado `SUPUESTO:` en código y docs hasta verificarse en la VM).

| Tema | Detalle | Certeza |
|---|---|---|
| frmf2xml sintaxis | `frmf2xml [opciones] archivo1 [archivo2…]`; `OVERWRITE=YES`; `USE_PROPERTY_IDS=NO` (nombres de propiedad). Envoltorio de `oracle.forms.util.xmltools.Forms2XML`. `frmf2xml.sh OVERWRITE=YES ORDERS.fmb` verificado en la VM | A (verificado) |
| frmf2xml tipos | `.fmb` → `<nombre>_fmb.xml` (verificado en la VM). `.mmb`, `.olb` → `_mmb.xml`, `_olb.xml`. convertir.py no supone el nombre: recoge cualquier `.xml`/`.pld` nuevo de la carpeta de trabajo | A (fmb verificado) / M (mmb, olb) |
| frmf2xml ubicación | Linux 12c: `$FORMS_INSTANCE/bin/frmf2xml.sh` (verificado: `/u01/app/oracle/config/forms_builder_19/bin/frmf2xml.sh`); no está en `ORACLE_HOME/bin` (allí solo hay una plantilla en `forms/templates/scripts/`). Escribe el XML junto al módulo. Windows: `frmf2xml.bat` | A (verificado) / S (Windows) |
| Salida de frmf2xml | Encabezado "Oracle Forms 12.2.1 Forms to XML Tool"; por archivo: "Processing module <archivo>" y "XML Module saved as <archivo>" (verificado). Usar para detectar éxito y versión | A (verificado) |
| frmcmp_batch | Existe en `$FORMS_INSTANCE/bin/frmcmp_batch.sh` y `$ORACLE_HOME/bin/frmcmp_batch` (verificado) | A (ubicación verificada) |
| .pll → .pld | `frmcmp_batch.sh module=x.pll module_type=LIBRARY script=YES logon=NO batch=YES` → `x.pld` junto al módulo (empieza con 2 líneas vacías). **Sin `logon=NO` (y sin userid) solo imprime la ayuda.** `help=yes` lista `Script` y `Parse`. Probado con un .pll creado desde un .pld con `parse=YES` (ida y vuelta idéntica) | A (verificado en la VM) |
| Códigos de salida | frmcmp_batch devuelve 0 siempre (también si el módulo no existe). frmf2xml: .fmb dañado o vacío → rc=1 y `ERROR - an exception has been encountered: / Failed to load fmb`; archivo inexistente → rc=0 y `File X does not exist`. **El éxito se detecta porque la herramienta dejó su archivo**, no por el código | A (verificado en la VM) |
| Python en la VM | Oracle Linux 8: `/usr/bin/python3` = 3.6.8. `convertir.py` es compatible con 3.6 | A (verificado) |
| Variables en la VM | `~/.bashrc` define `FORMS_BUILDER_HOME` (no `FORMS_INSTANCE`) y pone su `bin` en `PATH`; `NLS_LANG=AMERICAN_AMERICA.WE8MSWIN1252` (convertir.py lo sustituye por `…AL32UTF8`) | A (verificado) |
| Formato .pld (script=YES) | Al inicio, `.attach LIBRARY <NOMBRE> END NOCONFIRM` por librería adjunta: **sin ruta** aunque se adjunte con ruta y **en orden inverso** al de adjuntar. Luego las unidades en **orden alfabético** separadas por 2 líneas vacías (no sirven de separador: el código conserva sus líneas vacías y puede haber subprogramas anidados en columna 1). Los comentarios fuera de unidades se pierden. Sin nombre de módulo ni versión. Entrada de `parse=YES`: `.ATTACH LIB <nombre\|ruta> START` (cadena de `libde.so`). Bytes no ASCII pasan sin cambios con NLS_LANG WE8MSWIN1252 | A (verificado en la VM, /u01/prueba_paso4) |
| .pll → .pld alternativo | `rwconverter stype=pllfile dtype=pldfile` (documentado); requiere Reports | A sintaxis / S compatibilidad |
| rwconverter | `rwconverter batch=yes source=x.rdf stype=rdffile dest=x.xml dtype=xmlfile`; `BATCH=YES` suprime interacción; `COMPILE_ALL` no compila hacia XML. **No disponible en la VM actual** (Standalone Forms Builder no incluye Reports) | A (Reports 12.2.1.3) |
| rwconverter userid | ¿Necesario para rdf→xml? No claro. Opcional por variable de entorno, por stdin, nunca en argumentos | S |
| Reports 14c | No existe evidencia de Reports 14.1.2; SOD de Reports: sin funciones nuevas tras 12.2.x. rwconverter ⇒ instalación 12.2.1.x | M |
| FORMS_PATH | Obligatoria; separador `:` Unix, `;` Windows | A |
| FORMS_INSTANCE | Unix: `frmcmp.sh` está en `$FORMS_INSTANCE/bin` (verificado) | A (verificado) |
| FORMS_API_TK_BYPASS | `TRUE` si no hay DISPLAY en Unix (JDAPI). Configurado en la VM | A |
| TERM | `TERM=vt220` para `frmcmp_batch` en Linux (si no, FRM-91500) | M |
| Motif | `libXm.so.4` (paquete `motif`) y `libXp.so.6` (paquete `libXp`) requeridas; instaladas en la VM desde `ol8_appstream` | A (verificado) |
| Windows compilador | `ORACLE_HOME\bin\frmcmp.exe` | A |
| NLS_LANG y locale para frmf2xml | Usar **`NLS_LANG=<idioma>_<territorio>.AL32UTF8` y un locale UTF-8 válido (`LC_ALL=C.UTF-8`)**. Forms convierte desde el juego de caracteres del `.fmb` (MAIN_MENU.fmb guarda cp1256/AR8MSWIN1256) al de `NLS_LANG`, y la JVM convierte según `file.encoding`, que sale del locale. Si el locale es inválido (p. ej. `LC_CTYPE=UTF-8` reenviado por SSH desde macOS), Java queda en ASCII (`ANSI_X3.4-1968`) y todo carácter no ASCII se vuelve `U+FFFD`, cualquiera que sea `NLS_LANG`. Probado: WE8MSWIN1252 y AR8MSWIN1256 → `U+FFFD`; AL32UTF8 + `C.UTF-8` → árabe correcto, 0 `U+FFFD`, y los otros 5 XML idénticos byte a byte | A (verificado en la VM) |
| Referencias faltantes | Librerías/.olb no encontradas en `FORMS_PATH`: comportamiento no documentado. Medida: `FORMS_PATH` incluye todas las carpetas de entrada; stderr por archivo; el análisis marca "referencia no resuelta" | S |
| Formato XML frmf2xml 12.2.1.4 | Raíz `<Module version="122010400" xmlns="http://xmlns.oracle.com/Forms">` → `<FormModule>`. Hijos: `Block`, `Canvas`, `Window`, `LOV`, `RecordGroup`, `ProgramUnit`, `Trigger`, `Coordinate`. `Block` → `Item`, `Trigger`, `Relation` (en el maestro, con `DetailBlock`), `DataSourceColumn`. `Item` → `Trigger`, `ListItemElement`. Todos los elementos en el namespace de Forms | A (6 muestras) |
| Código en atributos | `TriggerText` / `ProgramUnitText` son atributos. Saltos de línea **doblemente escapados** (`&amp;#10;`): tras parsear queda el literal `&#10;` y hay que convertirlo a `\n`. Solo se vio `&#10;` | A (6 muestras) |
| Propiedades por defecto | frmf2xml solo escribe propiedades con valor distinto del defecto. `frmf2xml DUMP=ALL` escribe todas (atributos con prefijo `<MÓDULO>_default:` / `<MÓDULO>_overridden:`, mismo URI de namespace) y sirvió para **verificar la tabla `DEFECTOS`** de `extractors/forms_xml.py`: Block (DatabaseBlock=true, QueryDataSourceType=Table, Insert/Update/Delete/QueryAllowed=true, RecordsDisplayCount=1, LockMode=Automatic), Item (ItemType=Text Item, DataType=Char, MaximumLength=30, Required=false, DatabaseItem=true **también en botones y bloques de control**), Trigger ExecuteHierarchy=Override, Alert (Stop, OK, Cancel), Window (Document, no modal), Canvas Content, Relation (Deferred=false, **AutoQuery=true**, Non Isolated), ModuleParameter Char, RecordGroup Query, MenuItem (PL/SQL, Plain), MenuModule UseSecurity=false. El defecto de DMLDataName es QueryDataSourceName | A (verificado en la VM con DUMP=ALL) |
| Valores vacíos | `TabPageName=""`, `ReturnItem=""`, `SummaryBlockName=""` → `None` | A (observado) |
| Esquema XML oficial | `frmxmlsg.sh` (en `$FORMS_INSTANCE/bin`) genera `forms.xsd` (12.2.1): raíz `Module` → `FormModule` \| `MenuModule` \| `ObjectLibrary`. MenuModule → AttachedLibrary, Menu → MenuItem → MenuItemRole (`Index`,`Value`), ObjectGroup, ProgramUnit, PropertyClass, VisualAttribute, MenuModuleRole. ObjectLibrary → ObjectLibraryTab → cualquier objeto de Forms. Enumeraciones en texto (`CommandType` Null/Menu/PL/SQL, `ItemType`, `CanvasType`, ...). No existe elemento Timer (los timers solo se crean por código) | A (XSD generado en la VM) |
| Ida y vuelta XML ↔ binario | `frmxml2f.sh OVERWRITE=YES x.xml` crea el .fmb/.mmb/.olb; luego frmf2xml lo devuelve. Usado para generar fixtures sintéticos con el formato real de la herramienta. Verificado: el PL/SQL del menú va en `MenuItemCode` y el de inicio en `StartupCode`; `&` lleva escape simple (solo los saltos de línea van doblemente escapados); un separador recibe `Label="<New_Item>"`; `ProgramUnitType` siempre se escribe | A (verificado en la VM) |
| Pérdida de caracteres | `MAIN_MENU_fmb.xml` de `$LX_MUESTRAS_XML` tiene las etiquetas en `U+FFFD` (texto árabe perdido; causa en la fila NLS_LANG). `convertir.py` debe fijar `NLS_LANG=...AL32UTF8` y `LC_ALL=C.UTF-8` y avisar si un XML contiene `U+FFFD`; el extractor debe marcar esos campos con `no_extraido`. Muestra corregida; la dañada se conserva en `tests/fixtures/robustez/` | A (verificado en la VM) |
| Diccionario de datos (Oracle Free 23.26) | `DBA_SOURCE.TEXT` de un trigger empieza en `TRIGGER <nombre>` (sin CREATE); de paquetes/procedimientos en `PACKAGE`/`PROCEDURE`. Código envuelto: primera línea `PROCEDURE <nombre> wrapped` y luego `a000000`. Los NOT NULL de columna aparecen como check `SYS_C…` con `"COL" IS NOT NULL`. `MAX_VALUE` de secuencias tiene 28 dígitos (se lee como Decimal). `SELECT ANY DICTIONARY` basta para las vistas DBA_* | A (verificado en el contenedor) / S (11g, 12c, 19c) |
| Imagen gvenzl/oracle-free | `/container-entrypoint-initdb.d`: `*.sh` ejecutables se ejecutan, `*.sql` con `sqlplus / as sysdba` (CDB raíz: hay que cambiar a FREEPDB1), solo al crear la BD | A (leído del entrypoint) |
| APEX 26.2 en gvenzl/oracle-free | `-slim`: XDB `INVALID` en `dba_registry` y sin Oracle Text; el prerrequisito de `apxsilentins.sql` falla: `FAIL - Oracle APEX installation requires the Oracle XML Database database component` (aunque XMLTYPE/DBMS_XMLDOM funcionan). Imagen completa `:23`: XDB y CONTEXT `VALID`, APEX 26.2.0 instala sin errores | A (verificado 2026-12-05) |
| Imagen ORDS (`container-registry.oracle.com/database/ords:latest`) | ORDS 26.3.2, arm64, descarga sin login. Variables: `DBHOST`, `DBPORT`, `DBSERVICENAME`, `ORACLE_PWD` (SYS) y `ORACLE_USER_PWD` (obligatoria: contraseña de ORDS_PUBLIC_USER). Si se monta APEX en `/opt/oracle/apex` y la BD no lo tiene, lo instala con `apxsilentins.sql SYSAUX SYSAUX TEMP /i/` y sirve `/i/` desde ahí; además pone `PASSWORD_LIFE_TIME UNLIMITED` al perfil DEFAULT y contraseña aleatoria a APEX_PUBLIC_USER. Config en `/etc/ords/config`. Puerto HTTP 8080 | A (leído del entrypoint y ejecutado) |
| SQLcl 26.3.2 + APEXlang (ciclo) | Ciclo verificado con la app 900 (`apex/referencia/LEEME.md`): `apex export -applicationid 900 -exptype APEXLANG` escribe `<alias>/` (application.apx, pages/pNNNNN-*.apx, shared-components/, deployments/default.json, .apex/apexlang.json); `apex validate -input <carpeta>` informa archivo/línea/columna/tipo (`INVALID_PROPERTY`, `REFERENCE_NOT_FOUND`, `MISSING_REQUIRED_PROPERTY`, `DUPLICATED_COMPONENT`, `SYNTAX`); `apex import -input <carpeta>` reemplaza la app y no importa si hay errores; importar y reexportar da archivos idénticos; una página suelta no se importa; no admite comentarios `--` (usar `comments { comments: }`). Esquema del lenguaje: `apexlang_meta_data.json` dentro de `sqlcl/lib/ext/apexlang-compiler.jar` (`mmd/26.2.0-11+3480/apexlang.zip`). Ejecutado conectado como APP_DATA | A (verificado 2026-12-05) |
| SQLcl 26.3.2 | Arranca con Java 27 (avisos inofensivos de `final field mutated`). `help apex` documenta `apex export -applicationid <id> -exptype APEXLANG`, `apex export-components ... -exptype APEXLANG`, `apex validate -input <dir\|zip\|.apx>`, `apex import -input <dir\|zip\|.apx> [-id] [-workspaceid]`. `apex list` como APP_DATA funciona | A (ayuda del programa) / S (ciclo APEXlang real: paso 11 tarea 2) |
| Colima (perfil default) | Un puerto publicado como `127.0.0.1:1522:1521` no llega a la Mac; publicado sin IP tampoco cuando el control-master SSH de Lima está caído (`ha.stderr.log`: "failed to set up forwarding tcp port 1522", exit 255). Solución sin reiniciar Colima: túnel `ssh -F /dev/null -o IdentityFile=~/.colima/_lima/_config/user -o User=lima -p <puerto de ~/.colima/_lima/colima/ssh.config> -L 127.0.0.1:1522:127.0.0.1:1522 -N 127.0.0.1` (o `colima restart`) | A (verificado 2026-11-27) |
| Binario ROS (.fmb/.mmb/.olb/.pll) | Cabecera `ROS.60050` en 10.1.2, 11.1.2 y 12.2.1.4. Páginas de 4 KB que empiezan con su propio desplazamiento (u32 BE); byte 12 = tipo (0x72 tablas/código, 0x6c objetos); en 0x72 el u16 del byte 8 es la longitud en uso y **lo demás es basura de guardados anteriores, con restos de otros módulos** (por eso el `fmb_parser.py` de AWS mezclaba triggers). Detalle completo en `extractors/ros.py` | A (verificado con 29 binarios, 10 con XML de referencia) |
| Código en el binario | Fila con marca `$ ` (también `$"`, `$$`): nombre y trozos con longitud u32: `BEGIN\n`, texto exacto, `\nEND;` y en 11g/12c el marcador `TRIGGER (ÁMBITO)`; en unidades solo el texto (10g: trozo vacío antes). El ámbito del marcador no sirve (ítems copiados: `INTRNL.INTRNL`): el vínculo es el índice (primer campo de la fila) = propiedad 0x1d0 del objeto. Filas grandes van en páginas 0x6c propias que lista otra fila (índice, nº de páginas, páginas) | A (verificado; 1 registro de QAFE_FORM2 sin ubicar) |
| Almacén de objetos | Páginas 0x6c consecutivas desde la del registro 1 (en .olb pequeño, dentro de una página 0x72). Registro: u32, secuencia, u16 tipo, u32 padre, n × (u16 propiedad, u32 valor); dirección lógica = 0x10000 + desplazamiento en el flujo. Solo se guardan propiedades distintas del defecto. Tipos y propiedades en `extractors/binario.py` (formulario sonda `fuente/SONDA_FORM.xml`). Juego de caracteres del módulo en la propiedad 0x2e3 (id NLS: 1, 560, 873 vistos) | A (12.2.1.4) / M (10.1.2, 11.1.2) / S (flujo contiguo en módulos grandes) |
| Versión del binario | u32 seis bytes antes de "Copyright (c)" en la cabecera viva (0x0745BB20 = 12.2.1.4.0). **El `version` del XML de frmf2xml es la del conversor, no la del archivo** (las 5 muestras de AWS son 10.1.2.0.2) | A (verificado) |
| ItemType en el binario | Cambia entre versiones: 12.2.1.4 0=Bean 1=Check 2=Display 3=Tree 4=Image 5=List 6=Button 7=Radio 8=Text; 10.1.2 7=Button 9=Text; 11.1.2 sin verificar | A (12c, 10g parcial) |
| .rdf binario | Mismo contenedor ROS (`ROS.60050`, byte 15 = 0x2a) pero filas de código distintas; sin muestra con licencia ni XML de referencia: no se lee | — |
| Diseño convertir.py | Copia cada módulo a una carpeta temporal dentro de la salida y ejecuta ahí (no escribe en carpetas del cliente) | decisión |
| Java en la VM emulada | La JVM 8u202 se cae en código compilado por C1: `SIGSEGV` en `HashMap.putVal` (instalador, `EXIT=134`) y `SIGILL` en `HashMap.get` (WebLogic, ya con `UseAVX=0`). La CPU emulada anuncia avx/avx2/fma. Con `_JAVA_OPTIONS="-XX:UseAVX=0 -XX:-TieredCompilation"` (solo C2) terminaron los instaladores, RCU, WLST y arrancan AdminServer y WLS_FORMS (~6 min cada uno). La causa exacta (emulación de UTM/QEMU) es hipótesis | A (verificado en la VM) / S (causa) |
| Instalador Forms "Forms and Reports Deployment" | `INSTALL_TYPE=Forms and Reports Deployment` aceptado. En OL8 aborta con `Prereq failed` (faltan `compat-libcap1`, `compat-libstdc++-33`, paquetes de OL7): usar `-ignoreSysPrereqs`. Instala también **Reports**: `rwconverter` y `rwrun` en `fmw_runtime/bin` (sin probar) | A (verificado) |
| RCU 12.2.1.4 | Componentes válidos (`rcu -silent -listComponents`): STB, IAU, IAU_APPEND, IAU_VIEWER, OPSS, UCSUMS, MDS, WLS. **`WLS_RUNTIME` no existe** (`RCU-6065`). Acepta Oracle Free 23ai (`gvenzl/oracle-free:23`, FREEPDB1, usuario SYS) sin errores | A (verificado) |
| Dominio Forms por plantillas (WLST) | `writeDomain` sin el aviso `No domain has been read`. La instancia `components/FORMS/forms1` queda sin `server/`; la plantilla `forms/templates/config/default.env` trae `%ORACLE_HOME%`, `%JAVA_HOME%`, `%DOMAIN_HOME%`, `%FORMS_INSTANCE%`, `%JRF_COMPONENT_HOME%` sin sustituir. **El servlet lee otra copia**: `servers/WLS_FORMS/applications/formsapp_12.2.1/config/{formsweb.cfg,default.env}`, creada en el primer arranque de WLS_FORMS, con rutas a `components/FORMS/instances/forms1` (no existe). Sin ajustar → `FRM-93131 Cannot find base HTML file basejpi.htm`. `fmrweb.res` solo existe en `forms/templates/resource/<idioma>/` | A (verificado) |
| frmcmp_batch con BD | `batch=yes` no deja en el log `ORA-01017` (log vacío, sin `.fmx`); con `batch=no` sí se ve | A (verificado) |
| FSAL (`frmsal.jar`) | Falla con Java 27: `NoClassDefFoundError: java/applet/AppletStub`. Funciona con Zulu 8 arm64 (1.8.0_514) en la Mac | A (verificado) |

Gotchas conocidos (de `sample-oracleforms-to-angular-main/docs/FORMS_BEFORE_ENV.md`):
un `.fmb` re-guardado con `frmcmp_batch compile_all=yes` mueve el texto de triggers;
usar fuentes originales. Abrir un `.fmb` 11g en Forms 12c y guardarlo lo convierte a 12c:
trabajar siempre sobre copias.

Fuentes: docs.oracle.com (APEX AEMIG "Converting FormModules…", Forms 14.1.2
environment-variables y application-deployment, Reports 12.2.1.3 pbr_cla002/005/006/008,
Oracle Reports SOD), GitHub aoreshkov/oracle-forms-mcp issue #120, y pruebas en la VM
del usuario (2026-11-25).

## 6. Decisiones técnicas

- **Lexer PL/SQL propio** (respeta comentarios, cadenas, `q'[…]'`, `:BLOQUE.ITEM`).
  ANTLR grammars-v4 descartado: gramática enorme, runtime Python lento para cientos de
  módulos, no conoce el dialecto Forms. Reconsiderar solo con un caso que el lexer no cubra.
- **lxml** con `resolve_entities=False, no_network=True, recover=True, huge_tree=True`;
  `sourceline` para ubicaciones exactas.
- **Confianza por fuente**: XML oficial / .pld / BD = alta; binario = media si el archivo es de una
  versión con enumeraciones verificadas (12.2.x), baja en otro caso (paso 7; antes: código media, estructura baja).
- **Caché**: clave = sha256(archivo) + extractor + versión extractor + `SCHEMA_VERSION`,
  en `<salida>/.cache/`, escritura atómica; caché corrupta se ignora.
- **modelo/** se regenera completo en cada ejecución; las fechas solo en
  `reporte_ejecucion.json`.
- **Esquema 1.1.0** (tras la revisión de muestras, cambio aditivo): `Item.elementos_lista`,
  `Item.copia_valor_de`, `Bloque.columnas_fuente`, `Formulario.modulo_menu`. Se ignoran
  `DirtyInfo`, `Coordinate`, `Graphics` decorativos y atributos de fuente/posición/color.
  `schema/canonical-1.0.0.schema.json` se conserva como versión publicada anterior.
- **Esquema 1.2.0** (paso 3, aditivo): categoría de hallazgo `llamada`, `ColumnaGrupo.valores`,
  `ObjetoReporte` + `Formulario.objetos_reporte`, `BibliotecaObjetos.unidades_programa`,
  `Menu.usa_seguridad`. Se conservan los esquemas 1.0.0 y 1.1.0 publicados.
- **Analizador PL/SQL por tokens** (sin árbol sintáctico): `desconocido` = nombre sin calificar
  ausente del catálogo (`data/builtins.yaml`, se amplía sin tocar código); `llamada` = rutina
  calificada (`pkg.x`) o unidad de programa del módulo. Built-ins de nombre corto solo cuentan si
  se invocan (paréntesis o sentencia), salvo los de expresión (`FORM_SUCCESS`, `ERROR_CODE`...).
  Acceso de `:B.I`: escritura con `:=`/INTO, desconocido como argumento de rutina externa (puede
  ser OUT), lectura en otro caso. Techo: solo la primera tabla de cada consulta.
- Un XML con U+FFFD baja el artefacto a confianza `media` (si existe otra fuente, gana ella);
  un XML dañado que lxml recupera da confianza `media` + `no_extraido`; sin módulo con nombre → error.
- **BD en dos tiempos** (paso 6): `db-extraer` (red) escribe `<ESQUEMA>.lxbd.json`, instantánea ordenada y sin
  fechas (dos extracciones de la misma BD → mismos bytes, verificado); `ExtractorBd` (sin red) la convierte. Así la
  instantánea se genera en el cliente, se cachea por sha256 y las pruebas no necesitan BD. Se quitó `analizar --db`:
  las instantáneas se ponen en la entrada. Vistas DBA_* si hay privilegio, si no ALL_* (con aviso). Esquema sin objetos
  visibles → error y no se escribe archivo.
- `ObjetoBD.id` = `objeto_bd:<tipo_objeto>:<ESQ>.<NOMBRE>` (especificación y cuerpo comparten nombre; triggers y
  tablas están en espacios de nombres distintos). El archivo del modelo se nombra con el id sin el prefijo del tipo
  (para el resto de artefactos coincide con el nombre de antes).
- En triggers de BD se descartan los hallazgos `:NEW.`/`:OLD.`/`:PARENT.` (son columnas de la fila, no ítems).
- **Esquema 1.3.0** (paso 6, aditivo): categoría de hallazgo `estado_paquete`, `Riesgo` y `Artefacto.riesgos`.
  `USER`/`UID` (sin paréntesis) y `SYS_CONTEXT` → `sesion_bd` riesgo alto. `INSERT INTO t (cols)` ya no se toma
  como llamada a `T`. Extractores forms_xml, pld y reports_xml suben a versión 2.
- **Riesgos** (`analysis/riesgos.py`): se calculan sobre el modelo tras resolver duplicados (no se cachean).
  Hallazgos agrupados por categoría (sesión, estado de paquete, bloqueo, seguridad, alto riesgo, SQL dinámico;
  nivel = el mayor) + reglas: transacción multibloque (≥2 bloques con DML), roles de menú, reporte complejo
  (umbrales en `data/complejidad.yaml`), código envuelto, objeto inválido, `DEFAULT USER`.
- **Binarios (paso 7)**: `ros.py` lee el formato; `binario.py` arma un árbol con las etiquetas/atributos de
  frmf2xml y reutiliza `forms_xml` (mismas reglas, `fuente=binario`). Se decodifican solo las propiedades
  verificadas; el resto se declara en `no_extraido` (agrupado por propiedad, con la lista de objetos).
  Confianza: media si el archivo es 12.2.x (enumeraciones verificadas), baja en otras versiones.
  No se extraen: presentación, herencia de clases de propiedad/.olb, valor inicial de ítems de lista,
  librerías adjuntas de .pll, .rdf. El trigger interno `FORMULA-CALCULATION` se omite (frmf2xml no lo muestra).
- **Fusión (`merge.py`, sustituye la resolución por artefacto completo)**: base = mayor confianza (a igual
  confianza XML oficial > .pld > XML de reportes > BD > binario). Valor distinto -> se queda la base y se
  registra `Discrepancia`; valor solo en la otra fuente -> se toma y se registra; elementos emparejados por
  (nombre, ámbito, tipo); el código se compara sin el espacio final. `indice.json` lista todos los archivos
  de origen. Los riesgos se recalculan después.
- Se quitó `analizar --binarios`: los binarios se ponen en la entrada junto a los XML.
- **Paso 8 (sin cambio de esquema)**: grafo, complejidad y módulos **no van en `modelo/`** (son análisis derivados,
  se recalculan en cada ejecución y no se cachean); solo se llena `Libreria.adjuntada_por`. Salidas nuevas:
  `grafo/grafo.json|dot`, `docs/` (INVENTARIO, COMPLEJIDAD, RIESGOS, PREGUNTAS_ABIERTAS, `artefactos/<tipo>/<id>.md`,
  `modulos/<MOD>/REGLAS_DE_NEGOCIO.md`), `migracion/manifiesto_<MOD>.json|md` (`formato_manifiesto` "1").
  Todo se borra y reescribe en cada ejecución; sin fechas.
- **Grafo** (`analysis/grafo.py`): aristas navega, usa_menu, adjunta, lee, escribe, usa_secuencia, llama,
  ejecuta_reporte, depende, cuerpo (especificación → cuerpo), dispara (tabla → trigger), referencia (FK). Resolución
  por nombre en mayúsculas sin ruta/extensión; tabla sin esquema con varios candidatos → no resuelta. Lo no resuelto
  queda como nodo `resuelto: false` y pasa a PREGUNTAS_ABIERTAS. Subprogramas declarados en el propio código
  (anidados, privados de paquete) son locales. `DEFAULT&SMARTBAR`/`DEFAULT` (menú de Forms) no es referencia.
  Tablas de consultas de bloques/LOV/reportes por regex FROM/JOIN (techo: no ve tablas separadas por coma).
- **Complejidad** (`data/complejidad.yaml`): puntos = Σ peso × medida; módulo = suma; niveles por umbral.
  Índice relativo, no horas. Los umbrales de "reporte complejo" se movieron allí.
- **Módulos** (`analysis/modulos.py`): con `--modulos <yaml>` (patrones fnmatch sobre id o nombre, primer módulo
  que coincide) o propuesta automática (componentes conexos de formularios+reportes por navegación/ejecución de
  reportes; menús y formularios que navegan a ≥ `concentrador_min_destinos` → NAVEGACION). El resto se propaga a
  quien lo usa (un solo módulo → ese; varios → COMPARTIDO; nadie → SIN_REFERENCIAS; formularios/reportes/menús sin
  patrón → SIN_ASIGNAR). La configuración se valida antes de procesar.
- **Reglas de negocio** = candidatas deterministas (triggers de validación/DML/consulta, código con
  FORM_TRIGGER_FAILURE/RAISE_APPLICATION_ERROR, obligatorios, valores iniciales/permitidos, cálculos, relaciones,
  restricciones y triggers de BD). No se interpreta código. Se excluyen las unidades que Forms genera para relaciones.

- **Paso 9 (robustez y rendimiento, sin cambio de esquema)**: archivo vacío → error "archivo vacío" (si tiene
  extractor); enlace simbólico roto → error (antes se omitía en silencio). XML cuyos bytes no corresponden a la
  codificación declarada (lxml `ERR_INVALID_ENCODING`) → se vuelve a parsear como cp1252 (SUPUESTO, como el `.pld`),
  confianza media + `no_extraido` `codificacion` (`forms_xml.parsear_xml`, compartido con reportes); antes lxml
  "recuperaba" y deformaba los acentos. `.pld` con CRLF → `\n` (el XML ya lo normaliza el parser). Extractores
  forms_xml, reports_xml y pld suben a versión 3. `comparar` cubre toda la salida (modelo, grafo, docs, migración)
  salvo `reporte_ejecucion.json` y `.cache`. Módulo de `--modulos` sin artefactos → aviso.
- **Rendimiento**: los recorridos del modelo (`riesgos.codigos`, `render._elementos`) usan `model.hijos`, que
  solo visita los campos cuyo tipo puede contener modelos (`campos_anidados`, calculado una vez por clase) y
  lee `__dict__` en vez de iterar el modelo pydantic: 500 formularios de 200 ítems pasaron de 22 s a 7 s (salida
  idéntica byte a byte). Todo el modelo se mantiene en memoria (fusión, grafo y módulos lo necesitan): ~1,3 MB y
  ~13 ms por formulario, lineal (1000 formularios: 1,3 GB RSS, 13,4 s; desde caché 8,5 s). Techo documentado con
  `ponytail:` en `pipeline.analizar`.
- **Herencia entre formularios (2026-12-09, esquema 1.4.0, forms_xml v4)**: frmf2xml (DUMP=OVERRIDDEN) marca el
  objeto subclasificado con `ParentModule`/`ParentName`/`ParentFilename` (`ParentModuleType` 12 = formulario) y a sus
  hijos heredados con `SubclassSubObject="true"`; lo que no se sobrescribe (p. ej. `TriggerText`) no se vuelca
  (verificado con La Regional: 1.827 triggers con ParentModule y 1.496 por SubclassSubObject sin texto). `Trigger` y
  `UnidadPrograma` llevan `hereda_de` (módulo, ruta del objeto en el padre `NOMBRE`/`BLOQUE.NOMBRE`/`BLOQUE.ITEM.NOMBRE`,
  archivo). `herencia.resolver_herencia` (tras fusionar, fuera de la caché) copia el código del padre si es un
  formulario del modelo (`hereda_de.origen_codigo`; sigue cadenas hasta 5 niveles); si el trigger del padre está
  vacío (sin `TriggerText` ni herencia) queda sin código y sin `no_extraido`; si falta el padre o el objeto,
  `no_extraido` "heredado de X.Y; fuente no disponible" / "el objeto no está en el módulo padre". Aviso con totales.
  `complejidad` no suma el código heredado (`codigos(..., heredado=False)`): se cuenta en el padre. Padres `.olb`:
  sin resolver (el modelo de la biblioteca no guarda triggers).
- **Objetos de grupo ausentes**: `ObjectGroupChild` cuyo nombre no es un objeto de primer nivel del formulario (lo
  que frmf2xml reporta como "Object group child X has no real object") → `no_extraido` `grupos_objetos` con la
  lista y confianza media.
- **Clave de caché con la ruta relativa**: el resultado lleva la ruta en cada `origen.archivo`; sin ella, dos
  archivos idénticos con distinto nombre compartían artefactos y el aviso de fusión repetía el primer nombre.

### Clasificación por patrones (paso 12b, 2026-12-09)
- Diseño: `docs/superpowers/specs/2026-12-09-pipeline-hibrido-design.md` (§4.1, §5, §12).
- Firma = PL/SQL tokenizado con `plsql/lexer.py` (sin distinguir mayúsculas salvo cadenas) con capturas `{x}`,
  `{x:bind|cadena|numero|valor|rutina|llamada|token}`, `{x=A|B}`, `{x*}` (tokens balanceados, sin `;` ni SQL) y
  bloques `[? ?]` opcional, `[+ +]` uno o más, `[* *]` cero o más. Coincidencia ESTRICTA (todo el código);
  búsqueda con retroceso y tope de pasos. Captura repetida = mismo texto.
- Orden: capa cliente → acselx → base; dentro de la capa por `prioridad` (los genéricos de delegación van al final,
  900+). Solo se usan patrones `verificado`. Un error en el catálogo o en `desactivar.yaml` detiene antes de procesar.
- Restricciones contra el modelo: `item_no_base_datos`, `item_existe`, `item_del_bloque`, `item_actual`,
  `tabla_existe` (esta solo si hay instantánea de BD). Se añadieron las de ítem tras revisar 20 coincidencias
  al azar en La Regional (3 falsos positivos: comprobar otro ítem, asignar una global, sumar en otro bloque).
- Un built-in de riesgo alto (`builtins.yaml`) solo se acepta si la firma lo nombra (literal u opción; `{x:valor}`
  nombra USER/SYSDATE): una captura genérica no basta.
- Estados: reconocido (patrón@versión + capturas + categoría mecánico/delegación), no_reconocido (restriccion,
  usa_builtin_alto_riesgo, patron_parcial ≥3 tokens, sin_patron), heredado (se referencia el elemento del padre
  con su resultado; no cuenta), sin_codigo, no_extraido. Ids = los de `cobertura`.
- Arquetipo de bloque por fuente de datos, relaciones y permisos (crud_tabla, maestro_detalle, consulta,
  parametros_proceso = bloque sin datos con botón que llama rutinas, control); del formulario a partir de sus
  bloques (mixto si hay varios tipos de datos; lanzador_reporte si no hay bloques de datos y lanza reportes).
- Formas no reconocidas: normalizadas (`firma.forma`, sin nombres ni literales), ordenadas por formularios × líneas.
- `clasificacion/` no va en la caché ni en el esquema; `comparar` la incluye.

### Planificar y generar (paso 12c, 2026-12-09)
- `planificar <salida> [--cliente clientes/<c>/config]` → `plan/<FORM>.json` (`formato_plan` "1"), neutral al
  destino, desde `modelo/` + `clasificacion/`. Pantalla = bloque con tabla/vista con nombre (las otras fuentes no
  se generan: el bloque queda pendiente). Relaciones y `WhereClause` se reescriben a SQL con `:bloque_item`
  (`filtros`: de la fila elegida de otro bloque, de un parámetro de pantalla o desconocido). Lookups POST-QUERY
  (`lookup_descripcion`) con binds renombrados; LOV solo si su grupo es una consulta sin binds.
- Cada id de `cobertura` recibe `via`: generado (estructura o patrón de `plan.CUBIERTOS`), pendiente_ia (resto
  del código) o pendiente_humano (evidencia de riesgo alto de `analysis/riesgos.py`, TIMER, OBJETO_REPORTE,
  bloques de `generacion.yaml` → `bloques_humano`). `bloques_estandar` marca como generados los bloques que el
  destino reemplaza (barra TB_CTRL de Acsel/x).
- `generar <salida> <MÓDULO|FORM> --destino react --destino-dir clientes/<c>/react` exige la app creada desde
  `react/plantillas/aplicacion/`. Reescribe `api/src/<mod>/generado/`, `web/src/features/<mod>/generado/`,
  `web/src/routes/_app/<mod>/`, `web/src/generado/` (pantalla común: listado paginado por bloque + modal),
  `api/src/generado.module.ts`, el menú `web/.../data/generado.ts` (SUPUESTO: título de la ventana) y
  `<destino>/<MÓDULO>/generado/` (`TRAZABILIDAD_<FORM>.md`, `TAREAS_IA.json`, `manifiesto_generado.json`).
  `manual/<form>/reglas.ts` (api y web) se crean una vez y nunca se tocan. `main.ts` y `sidebar-data.ts` se
  enganchan una sola vez.
- Cambio y borrado por ROWID (`ROWIDTOCHAR`/`CHARTOROWID`, como Forms): no se inventan claves primarias.
  Tipos y longitudes del `.fmb` (sin instantánea de BD). Lookups: el PL/SQL original en un bloque anónimo por
  fila (N+1, como Forms). Botones con el nombre del built-in de Forms (CREATE_RECORD, DELETE_RECORD, COMMIT_FORM)
  como texto accesible: único texto que no sale del formulario.
- `TAREAS_IA.json`: un paquete por pendiente_ia con código, ítems, tablas (lexer), rutinas, built-ins y destino en
  `manual/`; el código heredado del mismo objeto padre va una vez (`tambien_en`).
- PL/SQL: solo el paquete `LX_<FORM>` de 12e (copiado a `<MÓD>/sql/`). La plantilla se copia a `clientes/<c>/react/aplicacion/` (sin `node_modules`;
  `npm ci --offline` usa la caché local de npm).
- Ganchos de `manual/` (12d, 2026-12-09). API (`Reglas`): por bloque `despuesDeConsultar`/`antesDeGuardar`, y
  `acciones` con nombre servidas en `POST api/<mod>/<form>/accion/:nombre` (misma transacción; 404 si no existe).
  Web (`ReglasWeb`): `validar` (bloque), `validarItem` (BLOQUE.ITEM, al salir si cambió, como WHEN-VALIDATE-ITEM),
  `botones` (BLOQUE.ITEM; la definición trae los botones visibles con su etiqueta del `.fmb`; devuelven el
  registro a guardar y el mensaje), `etiquetas` (cabeceras pintadas fuera del ítem) y `mensajeGuardado` (bloque;
  null = sin mensaje). Un 409 sin código ORA (ConflictException de `manual/`) se muestra tal cual, como la alerta.
  Una alerta de un POST-QUERY: `despuesDeConsultar` pone `aviso_` (texto o lista) en la fila y la pantalla lo muestra.
  `parametros` (clave = `param` del criterio): valor con el que se consulta al aplicar el criterio (p. ej. LPAD del
  KEY-NEXT-ITEM); `sinFilas` (bloque): MESSAGE cuando la consulta no trae filas. `validarItem` sin `mensaje` solo
  pone valores (cálculos de WHEN-VALIDATE-ITEM).
  Alertas frente a MESSAGE (2026-12-11): `validar`, `validarItem.mensaje` y `sinFilas` aceptan un texto (MESSAGE →
  aviso/toast) o `alerta('texto')` de `@/generado/logica` (SHOW_ALERT, ALERTA, FR_SHOW_ALERTA → ventana modal con
  Aceptar, en cola). `aviso_` y el 409 de `manual/` son siempre alerta modal. SUPUESTO: título = el de la pantalla.
- LOV con binds (12d): `planificar` reescribe sus binds como los filtros (`pantalla`, `bloque` = fila elegida,
  `registro` = campo del registro abierto, sin colapsar espacios); `lov` en los criterios de pantalla y
  `lovs_parametros`. La API recibe los binds por query string. La Regional: LOV pendientes 1.157 → 611 (423 en
  ítems de bloques de control que no son criterios, 128 sin ítem que las use, 42 con :GLOBAL/:PARAMETER/:SYSTEM,
  14 grupos que no son consulta, 4 otros).
- Fila a mano con estado `pendiente-humano: <razón>`: sale de `TAREAS_IA.json` y cuenta como pendiente-humano.
- **Destino APEX (2026-12-10, spec `2026-12-10-generar-apex-y-skills-design.md`).** `generar --destino apex
  --destino-dir clientes/<c>/apex` (`generacion/emisores/apex.py` + `plantillas/apex/`); lo común a los dos emisores
  en `generacion/comun.py` (golden de React en `tests/golden/generar_react/`). Por pantalla: listado (Interactive
  Report, `ROWIDTOCHAR(ROWID) AS LX_ROWID`) en `<base>+2k` y modal (región form, clave ROWID verificada en
  `apex import`) en `<base>+2k+1`; base propuesta = 1000 + 100 × posición alfabética del módulo en `plan/` (o la primera libre),
  y los números asignados no cambian nunca (`<destino>/paginas_apex.json`); 25 pantallas por módulo como máximo
  (ErrorGenerar); LOV con nombre `<mod>-<form>-<lov>`; las tareas salen de todos los formularios del módulo; `<base>+50..99` manuales. Un detalle (filtros de un bloque generado) no tiene
  listado: va como Interactive Report en la modal del maestro, con alta que lleva la clave del maestro. LOV solo
  sin binds y con un único retorno a un campo con columna. Lo no cubierto (lookups, LOV con binds, criterios y
  parámetros de pantalla, pantallas filtradas por otra cosa) pasa a pendiente_ia con `sin generador en destino
  apex`. Paquete manual `<MÓDULO>/sql/<mod>_<form>_manual_pkg.sql` (se crea una vez) con los ganchos `al_cargar`,
  `validar` (devuelve el texto del error), `antes_de_guardar` y `despues_de_guardar` (`p_operacion` = `:REQUEST`
  = INSERT/UPDATE/DELETE). `navigation-menu.apx` es del generador. `apex validate` sin conexión en
  `test_generar_apex.py::test_apex_validate` (se omite sin SQLcl).
- Skills `migrar-react` y `migrar-apex` (2026-12-10): parten de `planificar` + `generar` y resuelven solo
  `TAREAS_IA.json`; filas a mano en `<MÓDULO>/TRAZABILIDAD_<FORM>.md`; cierre con `cobertura` sobre
  `generado/TRAZABILIDAD_<FORM>.md`.
- Pendiente del extractor: `librerias_adjuntas` del formulario sale vacío aunque el XML trae `<AttachedLibrary>`
  (CONTFIAN: LIBACSEL, WEBUTIL).
  El spec generado deja `svc.reglas = {}`: prueba solo el SQL; `manual/` tiene sus propias pruebas.
- Lo resuelto a mano va en `<destino>/<MÓDULO>/TRAZABILIDAD_<FORM>.md` (filas con el id entre comillas invertidas):
  `generar` copia esas filas en lugar de la pendiente, las quita de `TAREAS_IA.json` y las cuenta como
  `resuelto_manual` en el manifiesto.
- `bloques_estandar` también cubre los triggers **heredados** de ese bloque (p. ej. `TB_CTRL` → `FR_TB`); un
  trigger propio del formulario en el bloque sigue pendiente.

### Verificar y aprender (pasos 12d y 12f, 2026-12-10)

Diseño `docs/superpowers/specs/2026-12-10-verificar-aprender-design.md`; plan
`docs/superpowers/plans/2026-12-10-verificar-aprender.md`.
- `verificar <salida> <MÓD> --destino react|apex --destino-dir <dir> [--build]` (`verificar.py`): por formulario
  del manifiesto, cobertura 0/0 sobre `generado/TRAZABILIDAD_<FORM>.md`, tareas cerradas (un pendiente con fila y
  tarea cuenta una vez), **`pendiente-humano` es diferencia** (decisión de Mario: «0 diferencias» = terminado),
  archivos del manifiesto (y `paquete_manual` en APEX), filas `migrado` a mano que citan `manual` con su
  `Origen: <id>` en `manual/` o en el `*_manual_pkg.sql` (varios ids por línea; se quita `.:;` final), rutas citadas
  (spans sin espacios con `/` y sin `...`) existentes, `no migrado` con razón, y sombra leída de
  `RESULTADOS_SOMBRA_<FORM>.md` (si falta: «sin sombra», no es diferencia). APEX: `apex validate` si hay SQLcl;
  React: `npm run build` con `--build`; si no, «omitido». Escribe `<MÓD>/VERIFICACION.md` + `.json`; salida 0/1/2.
- `patrones proponer <salida> --destino-dir <dir>` (`patrones/aprender.py`): filas `migrado` de
  `<MÓD>/TRAZABILIDAD_<FORM>.md` (no el `TRAZABILIDAD.md` antiguo) que `clasificar` deja en `no_reconocido` →
  forma normalizada → cuenta esa forma en todo el cliente → `patrones/candidatos/<c_hash>/` (en `.gitignore`): firma
  exacta desde la forma, `entrada.pls` sintético, `descripcion`/`destinos` en `PENDIENTE`, solo triggers con prefijo
  estándar (`WHEN-`, `KEY-`, `PRE-`, `POST-`, `ON-`), `evidencia` solo con cifras. Nada del cliente llega a git.
- `patrones promover <cid> --capa base|acselx [--grupo]`: es la aprobación humana. Prueba en una copia del catálogo
  (YAML válido, sin `PENDIENTE`, **todos** los casos de `pruebas/` en verde) y solo entonces escribe
  `<capa>/<grupo>/<id>.yaml` (grupo por defecto `aprendidos` o el del patrón reemplazado; versión +1 si reemplaza),
  `pruebas/<id>/` y borra el candidato. `probar_caso` (en `aprender.py`) es también lo que usa `test_patrones`.
- Lección: las formas exactas casi no se repiten (FIANZAS: 18 candidatos, 17 en un solo formulario); el valor está
  en que una persona amplíe la firma antes de promover.

### Extracción a paquetes (paso 12e, 2026-12-11)

Diseño `docs/superpowers/specs/2026-12-11-extraccion-paquetes-design.md`; plan
`docs/superpowers/plans/2026-12-11-extraccion-paquetes.md`.
- `generacion/paquetes.py` (sin red): candidatos = `TRIGGER:`/`UNIDAD:` en `pendiente_ia` con código. Reglas en orden
  (la primera que se cumple va a `paquete_descartado`): `unidad:<tipo>` (unidades que no son procedimiento/función),
  `consulta:<S>` (solo SELECT/INSERT/UPDATE/DELETE/MERGE/SECUENCIA), `control_errores:<S>` (solo RAISE, WHEN OTHERS,
  RAISE_APPLICATION_ERROR), `mensaje:<S>` (solo MESSAGE), `categoria:<cat>` (cualquier otra: `:GLOBAL`, `:SYSTEM`,
  navegación, transacción…), `unidad_con_items`, `llamada:<S>` (resuelta si el nombre o su prefijo está en la
  instantánea de BD o es una unidad extraída; unidades hasta punto fijo), `sin_sql`, `mensaje_sin_raise` y, tras
  traducir, `builtin:<N>` (red de seguridad). La regla de `:SYSTEM` antes que `COMMIT_FORM` gana por orden de
  aparición (ORDERS `CTRL.TOTALS_BTN` → `categoria:variable_system`).
- Error (opción b): `MESSAGE(x)` → `v_lx_mensaje := x` (primer argumento) solo si un `RAISE FORM_TRIGGER_FAILURE`
  le sigue en la misma secuencia de sentencias (BEGIN/IF/LOOP/CASE suben el nivel; ELSE/ELSIF/WHEN/EXCEPTION o el
  END del bloque cortan; RETURN/GOTO/EXIT en cualquier nivel también); RAISE → `RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje)`. Sobre tokens: cadenas y
  comentarios intactos.
- Firma: `p_<item>` (o `p_<bloque>_<item>` si se repite), modo IN si solo se lee y IN OUT si se escribe (nunca OUT:
  una escritura condicional que no ocurre dejaría el ítem en NULL; Forms lo conserva — revisión final),
  tipo NUMBER/DATE/VARCHAR2 del ítem; `tabla`/`columna` del campo del plan. Procedimiento `<BLOQUE>_<ITEM>_<EVENTO>`,
  > 30 → 25 + `_` + 4 hex de sha1. `DECLARE` → sus declaraciones tras `IS` (el BEGIN principal es el último del nivel
  superior). Unidades: privadas, texto tal cual, antes de los triggers (`"privada": true`, sin llamada desde el
  destino). Si `LX_<FORM>` ya está en la instantánea con otro texto (normalizado: mayúsculas, sin espacios, sin
  `CREATE OR REPLACE` ni `/`), aviso y no se genera; con el mismo texto (reinstalado y reextraído) se genera igual.
- `sombra/lx_paquetes.py`: casos = producto cartesiano (≤ 20) de 3 valores distintos de la columna + NULL (o
  NULL/0/1, NULL/'A', NULL/fecha); camino legado = original traducido + `bind_items` con las unidades privadas
  declaradas en el bloque; error comparado por (código, primera línea); secuencia → OUT por nulidad.
  `RAISE_APPLICATION_ERROR` pasó a `lx_sombra._DE_LA_BD` (es PL/SQL de la BD).
- Techo conocido (`ponytail:` en `extraer`): unidades en orden del modelo, sin declaraciones adelantadas.

## 7. Datos de prueba

| Origen | Uso | Licencia |
|---|---|---|
| `$LX_MUESTRAS_XML/*_fmb.xml` (6 XML reales generados con frmf2xml de Forms 12.2.1.4 a partir de los .fmb de muestra; regenerados el 2026-11-25 con `NLS_LANG=AL32UTF8` + `LC_ALL=C.UTF-8`, sin `U+FFFD`) | **Fixtures principales del extractor de formularios (paso 3)** y golden. Los XML sintéticos solo cubren lo que estos no tengan (menús, .olb, casos borde) | MIT-0/MIT (derivados de los .fmb de AWS) |
| `tests/fixtures/robustez/MAIN_MENU_ufffd_fmb.xml` (conversión original de MAIN_MENU con locale roto: 6 etiquetas en `U+FFFD`) | Prueba de detección de caracteres perdidos en el extractor (paso 3) | MIT-0/MIT (AWS) |
| `../sample-oracleforms-to-angular-main/pipeline/sample-inputs/forms/*.fmb` (6, cabecera `ROS.60050`) | Fixtures de binarios (paso 7) y golden. Comparación binario vs. XML oficial para medir la precisión del extractor heurístico | MIT-0/MIT (AWS) |
| `../sample-oracleforms-to-angular-main/infrastructure/seed-sql/*.sql` | Carga de BD de prueba (paso 6) | MIT-0 |
| `../Reports-master/Employee_as_supplier_Report.rdf` + `Report1_151217.txt` | Pruebas heurísticas de `.rdf` (indicado por el usuario). **Sin licencia en el repo de origen**: se referencia por ruta, no se copia a `tests/`. Paso 7: solo se inspeccionó el formato (no se lee) | sin licencia |
| `$LX_MUESTRAS_BIN` (`../muestras-bin`: copia de los 6 `.fmb` de AWS) | Precisión del extractor de binarios contra `$LX_MUESTRAS_XML` (paso 7) | MIT-0/MIT (AWS) |
| `tests/fixtures/sinteticos/binarios/` (SINT_FORM/SONDA_FORM .fmb, SINT_MENU.mmb, SINT_OLB.olb de frmxml2f; SINT_LIB*.pll de `frmcmp_batch parse=YES`, Forms 12.2.1.4 en la VM) + `SONDA_FORM_fmb.xml` | Extractor de binarios: mapeo de propiedades y precisión (paso 7) | propios |
| `../oracle-forms-examples-master` (3 .fmb 11.1.2, Apache-2.0), `../oracle_apps_case_study-master/Forms` (12 .fmb 10.1.2, sin licencia), `../Oracle-pl-sql-Forms-Reports-master` (3 .fmb 10.1.2, sin licencia) | Robustez del lector ROS (paso 7, sin XML de referencia). Se referencian por ruta, no se copian | ver columna uso |
| `tests/fixtures/sinteticos/pld/SINT_LIB*.pld` (fuente a mano en `fuente/`, pasada por `frmcmp_batch parse=YES` + `script=YES` reales) | Extractor .pld (paso 4) y golden | propios |
| `tests/fixtures/sinteticos/reportes/SINT_REP.xml` (escrito a mano; formato de rwconverter SUPUESTO) | Extractor de reportes (paso 5) y golden | propios |
| `tests/fixtures/bd/*.lxbd.json` (APP_DATA, APEX_SAMPLE de las semillas AWS; LX_SINT de `docker/sql/sinteticos.sql`, escrito a mano) | Extractor BD y riesgos (paso 6) y golden. Instantáneas reales de `db-extraer` contra el contenedor | MIT-0 (AWS) / propios |
| `tests/generador.py` (sistema sintético de n formularios, librerías, menús y reportes; determinista) | Rendimiento (paso 9): `tests/test_rendimiento.py` (`LX_RENDIMIENTO_N`, 50 por defecto) | propios |
| XML sintéticos (rwconverter, .pld, .mmb, .olb, casos borde) | Pasos 3–5, solo para lo no cubierto por muestras reales. Cada archivo con `<!-- SINTÉTICO -->` / `-- SINTÉTICO` | propios |

`MAIN_MENU.fmb` es un formulario, no un menú `.mmb`.

Revisión de muestras reales (2026-11-25): las 6 son formularios de Forms 12.2.1.4.
Contenido: 8 bloques (uno de control, `CTRL`; `BLOCK7` sin fuente ni `DatabaseBlock="false"`),
92 ítems (botón, texto, display, lista), 65 triggers en los tres niveles, 4 unidades de programa
(solo procedimientos), 2 LOV con grupo de registros por consulta, 1 relación, 1 ítem con propiedades de resumen vacías (`FINAL_AMOUNT`, `CalculateMode="None"`: no es calculado).
Casos para el analizador: `CALL_FORM('D:\dp_project\X.fmx')` con rutas Windows fijas
(normalizar a nombre de formulario), `pkg_pricing.line_unit_price`, secuencias `order_seq`/`item_seq`.
**No cubiertos** por las muestras reales: `.mmb`, `.olb`, alertas, parámetros, librerías adjuntas,
grupos de objetos, atributos visuales, canvas de pestañas/apilados, checkbox/radio, funciones y
paquetes → cubiertos desde el paso 3 por `tests/fixtures/sinteticos/` (fuente escrita a mano en
`fuente/`, pasada por frmxml2f + frmf2xml 12.2.1.4 reales; `dump_all/` = mismos módulos con
DUMP=ALL). Siguen sin cubrir: clases de propiedad, editores, eventos, `.olb`/`.mmb` reales de
un cliente y XML de Forms 11g/14c.

VM del usuario (resuelto 2026-11-25):
- Oracle Linux 8.9 x86_64 en UTM (emulación), IP 192.168.64.3, acceso `ssh forms-vm`, usuario `oracle`.
- Oracle Forms **Standalone Forms Builder** (sin WebLogic ni Reports): 12.2.1.4 hasta 2026-12-11
  (JDK 8u202, `fmw`, `forms_builder`); desde entonces 12.2.1.19 (JDK 8u513,
  ORACLE_HOME=/u01/app/oracle/product/fmw19 ; FORMS_INSTANCE=/u01/app/oracle/config/forms_builder_19).
- frmf2xml probado con éxito sobre los 6 .fmb de muestra.
- Carpetas: `/u01/entrada_conversion` (copias de .fmb) y `/u01/salida_conversion` (XML).
- **No hay rwconverter** (Reports no instalado). La conversión .rdf → XML queda pendiente
  de una instalación completa de Forms & Reports o del entorno del cliente.
- No hay base de datos en la VM: el paso 6 usa el contenedor `gvenzl/oracle-free` en la Mac.
- `frmcmp_batch` .pll → .pld verificado (2026-11-25) con `/u01/prueba_pll/LIBPRUEBA.pll`.
- Prueba real del paso 2 en `/u01/prueba_paso2` (6 .fmb + 1 .pll en subcarpeta con espacio + 1 .fmb dañado).
- Desde 2026-12-05 hay además un **runtime de Forms** (WebLogic + Forms Services + Reports) en un Oracle Home
  aparte, `/u01/app/oracle/product/fmw_runtime`; dominio `/u01/app/oracle/config/domains/forms_domain`; scripts,
  secretos y `.fmx` en `/u01/lx-runtime`. Entorno aislado con el alias `lxrt` (`/u01/lx-runtime/env.sh`). El Builder
  (`fmw`, `~/.bashrc`) no cambió. Detalle en `docs/guia-forms-runtime.md`.

## 8. Plan por fases

Cada paso termina con: pruebas ejecutadas, resumen al usuario y espera de aprobación.

### Paso 0 — Diagnóstico ✔ (2026-11-25)
Proyectos de referencia leídos, herramientas Oracle verificadas (§5), estructura,
dependencias y esquema aprobados.

### Paso 1 — Esqueleto, CLI, modelo, registro y caché ✔ (2026-11-25)
- `pyproject.toml` (entradas `legacy-extractor` y `lx`), `.gitignore`, `.env.example`.
- `model.py`: modelo canónico 1.0.0 (Formulario, Menu, Libreria, Reporte,
  BibliotecaObjetos, ObjetoBD; Elemento con origen/confianza/no_extraido/discrepancias;
  Hallazgo para el analizador PL/SQL). `schema/canonical-1.0.0.schema.json`.
- `pipeline.py`: descubrimiento recursivo estable, clasificación por extensión y raíz XML,
  caché, aislamiento de errores, `reporte_ejecucion.json`, resumen en consola.
- `cli.py`: `analizar`, `validar-modelo`, `comparar`, `todo`, `esquema`;
  `convertir` (paso 2) y `db-extraer` (paso 6) responden "pendiente".
- Pruebas: `tests/test_modelo.py`, `tests/test_pipeline.py` (extractor falso).

### Antes del paso 2 — Revisión de muestras reales ✔ (2026-11-25)
Hallazgos en §5 y §7; esquema 1.1.0 (§6). Pérdida de caracteres verificada y resuelta en la VM
(§5, fila NLS_LANG). XML correctos en `/u01/prueba_utf8` de la VM.
Revisar los XML de `$LX_MUESTRAS_XML`: elemento raíz, versión, namespaces, cómo vienen
triggers, unidades de programa, bloques, ítems, LOVs y relaciones. Indicar si el modelo
canónico 1.0.0 necesita ajustes. No modificar nada sin aprobación.

### Paso 2 — Fase convertir ✔ (2026-11-25)
- `convert/convertir.py` solo stdlib: descubre .fmb/.mmb/.olb/.pll/.rdf, invoca
  frmf2xml / frmcmp_batch / rwconverter, misma estructura de carpetas, stdout/stderr y
  código de salida por archivo, `manifest_conversion.json` (hash, tamaño, herramienta,
  versión detectada, estado), `--dry-run`, timeout por archivo, reanudable por hash.
- Detección de éxito y versión con la salida verificada de frmf2xml (§5).
- `convertir.sh` (Linux) y `convertir.ps1` (Windows): variables de entorno.
- Pruebas en Mac con herramientas simuladas (scripts falsos en PATH). Prueba real en la
  VM (`ssh forms-vm`) para frmf2xml y frmcmp_batch; rwconverter en el cliente o en una
  instalación completa futura.

### Paso 3 — XML de formularios y menús + lexer PL/SQL + analizadores ✔ (2026-11-26)
- `extractors/forms_xml.py`: FormModule/MenuModule/ObjectLibrary → modelo.
- `plsql/lexer.py` y `plsql/analyzer.py`: :GLOBAL/:SYSTEM/:PARAMETER, ítems de otros
  bloques, navegación, SET_*_PROPERTY, transacciones, consultas, SQL dinámico,
  errores/mensajes, alto riesgo (timers, DDE, OLE, beans, WebUtil, HOST).
- `data/builtins.yaml`: catálogo (categoría, riesgo, patrón NestJS/React); desconocidos.
- Fixtures: XML reales de `$LX_MUESTRAS_XML` como fuente principal; XML sintéticos marcados
  solo para lo que no cubran (menús, .olb, casos borde).

### Paso 4 — Extractor .pld ✔ (2026-11-27)
`extractors/pld.py`: unidades delimitadas por conteo de bloques sobre tokens (no por líneas vacías),
librerías adjuntas, hallazgos del analizador (las llamadas entre librerías se resuelven en el paso 8).
Codificación no UTF-8 → WE8MSWIN1252 (SUPUESTO) y confianza media.

### Paso 5 — Reportes desde XML de rwconverter ✔ (2026-11-27, sintético)
Parámetros, modelo de datos (consultas, grupos, columnas, enlaces), fórmulas/placeholders,
triggers de reporte y formato, unidades, layout jerárquico, salida.
`extractors/reports_xml.py`. **Formato completo SUPUESTO**: no hay XML real de rwconverter (sin Reports en la VM);
fixture escrito a mano `tests/fixtures/sinteticos/reportes/SINT_REP.xml`. Las unidades referenciadas como trigger,
fórmula, validación o trigger de formato se guardan en ese lugar y no se repiten en `unidades_programa`.
Catálogo: paquete `SRW.*` agregado a `data/builtins.yaml`.

### Paso 6 — Base de datos y detectores de riesgo ✔ (2026-11-27)
- `extractors/db.py` (oracledb thin; DBA_/ALL_SOURCE, ALL_DEPENDENCIES, etc.; sin DBMS_METADATA: el diccionario basta).
- `db-extraer`. Docker compose (oracle-free, puerto 1522) en la Mac.
- Seeds de AWS + casos sintéticos (trigger de auditoría con USER/SYS_CONTEXT, paquete con
  estado). Riesgos: sesión, estado de paquete, bloqueo, transacciones multi-bloque,
  seguridad en menús/código, alto riesgo, reportes complejos.

### Paso 7 — Extractores heurísticos de binarios + merge ✔ (2026-11-27)
`extractors/ros.py` (formato ROS por ingeniería inversa, §5), `extractors/binario.py` (.fmb/.mmb/.olb/.pll),
`merge.py` (discrepancias por campo). En vez de buscar cadenas como `fmb_parser.py`, se respeta la parte en
uso de cada página (sin basura de otros módulos) y se decodifica el almacén de objetos. Precisión medida
fusionando con el XML oficial: 0 diferencias en SINT_FORM/SINT_MENU/SINT_OLB/ORDERS; en las 5 muestras
10.1.2 solo la versión (el XML trae la del conversor); SONDA_FORM: 1 (fecha formateada por frmf2xml);
listas: valor inicial declarado `no_extraido`. `.pll` = `.pld` en unidades y código. `.rdf`: no se lee.

### Paso 8 — Grafo, complejidad, módulos, documentación y manifiestos ✔ (2026-11-27)
grafo JSON + DOT; `complejidad.yaml` configurable (fórmula documentada, no son horas);
módulos por `config/modulos.yaml` o propuesta automática por grafo; docs Markdown
(INVENTARIO, por artefacto, REGLAS_DE_NEGOCIO por módulo, RIESGOS, COMPLEJIDAD,
PREGUNTAS_ABIERTAS); `migracion/manifiesto_<modulo>.json|md`.

### Paso 9 — Robustez, rendimiento y documentación final ✔ (2026-11-27)
Archivos corruptos/vacíos, latin1/WE8MSWIN1252, espacios, rutas Windows; conjunto
sintético de cientos de módulos (tiempo y memoria con tracemalloc); README y docs/.
`tests/test_robustez.py` (extremo a extremo con los extractores reales), `tests/generador.py` +
`tests/test_rendimiento.py`, docs/ completos (§4). Decisiones en §6.

### Paso 10 — Informes por cliente y módulo + estimación ✔ (2026-12-05, aprobado)
Objetivo: repartir el trabajo por módulo/submódulo y entregar un informe técnico-ejecutivo (alcance, riesgos,
estimación) neutral respecto de la tecnología destino (la comparación de tecnologías es posterior).
- `modulos.yaml`: `submodulos` opcionales por módulo (`analysis/modulos.submodulos`); lo no asignado por patrón
  toma el submódulo de quienes lo usan dentro del módulo, si no queda en la parte común (COMUN).
- `data/estimacion.yaml` + `analysis/estimacion.py`: horas [mín, probable, máx] por tipo y nivel de complejidad,
  más horas por riesgo, transversales (% de construcción) y contingencia; esperado PERT. **Valores SUPUESTO sin
  calibrar.**
- **Calibración con FIANZAS (2026-12-14, aprobado por el usuario):** dos modos. `asistida` (IA + desarrollo y
  pruebas humanas) = tradicional × `factor_asistida` 0,44; es la de `informes/`. `tradicional` (a mano) solo va a
  `migracion/estimacion_interna.json` (seguimiento interno: asistida, tradicional y por artefacto). Horas reales
  de los 4 formularios (las dio el usuario): CONTFIAN 80, FIRMFIAN 22, HOJAFIAN 44, PLANFIAN 44 = 190 h frente a
  435 h esperadas en tradicional; asistida 90,7 / 19,1 / 40,8 / 40,8 (desvío +13 %, −13 %, −7 %, −7 %). Objetos de BD
  en 0 h (el destino usa la misma BD; lo que pasa de Forms a paquetes `LX_*` va en las horas del formulario).
  Librerías estándar de Oracle (`librerias_estandar`: WEBUTIL, RP2RRO, D2KWUTIL) = reemplazo [1, 2, 4] h, sin
  riesgos. FIANZAS queda en 454 h asistida / 1 032 h tradicional (antes 1 669 h). SUPUESTO: un solo módulo;
  menús, librerías propias (LIBACSEL 62,5 h), reportes y la tabla tradicional siguen sin horas reales. Los
  pesos de `complejidad.yaml` no cambian (el nivel ordena bien los 4 formularios; con 4 puntos un ajuste
  fino sería sobreajustar).
- `analizar` escribe `informes/<MÓDULO>/datos_informe.json` + `BORRADOR.md` y `informes/resumen_cliente.json` +
  `RESUMEN_CLIENTE.md`. Confidencialidad: sin código fuente ni valores de discrepancias
  (`test_informes_sin_codigo_fuente`); sin nombres de tecnologías (`test_informes_neutrales_en_tecnologia`).
- Skill `.claude/skills/informe-migracion` (`<salida> <MÓDULO>` o `<salida> CLIENTE`): el agente redacta
  `<cliente>/informes/INFORME_<MÓDULO>.md` / `INFORME_CLIENTE.md` leyendo SOLO `datos_informe.json` y
  `resumen_cliente.json` (decisión del usuario: el código fuente nunca sale de la red). `.claude/settings.json`
  niega `Read` sobre fuentes, convertidos, modelo, docs, migracion, grafo y .cache de `clientes/**` (no cubre `Bash`).
  Probado con formstoreact: INFORME_MOD_ORDERS.md e INFORME_CLIENTE.md, cifras solo del JSON, sin tecnologías.
- Descripciones de riesgo neutrales (sin NestJS/Node/API); golden regenerados (solo esas descripciones).

### Paso 11 — Migración a APEX con skills (en curso, 2026-12-05)
Plan `docs/superpowers/plans/2026-12-05-migracion-apex.md`; diseño `docs/superpowers/specs/2026-12-05-migracion-apex-design.md`.
- Tarea 1 ✔ entorno APEX 26.2 + ORDS 26.3.2 + SQLcl 26.3.2 (`docs/guia-apex-local.md`); `lx-oracle` pasó a la
  imagen completa (APEX exige XML DB).
- Tarea 2 ✔ app de referencia 900 y ciclo APEXlang verificado (`apex/referencia/LEEME.md`).
- Tarea 3 ✔ `legacy-extractor cobertura <modelo.json> <TRAZABILIDAD.md>` (0 completo, 1 faltan/sobran, 2 no es
  formulario ni menú). Sufijo `@EJECUCION` en triggers solo si dos comparten ámbito y nombre.
- Tarea 4 ✔ motor `apex/`, `react/README.md`, skill `migrar-apex`, `tests/test_motor_apex.py`.
- Pendiente: pilotos CATEGORIAS, ORDERS, MAIN_MENU (tareas 5–7) y cierre (tarea 8).

### Paso 12 — Pipeline híbrido (en curso, 2026-12-09)
Diseño `docs/superpowers/specs/2026-12-09-pipeline-hibrido-design.md` (§11 pasos 12a–12f).
- 12a ✔ `convertir` + `todo` de La Regional; herencia y objetos de grupo ausentes. Pirámide pendiente (VM 12.2.1.19).
- 12b ✔ (aprobado 2026-12-11) motor de firmas, catálogo base/acselx, `clasificar`.
- 12c ✔ (aprobado 2026-12-11) `planificar` + `generar --destino react`; piloto FIANZAS de La Regional.
- 12d en curso (2026-12-09): ganchos nuevos de `manual/` en el emisor React, trazabilidad a mano por formulario y
  `bloques_estandar` para triggers heredados. FIRMFIAN, PLANFIAN y CONTFIAN resueltos (`cobertura` 0/0 en los tres; api 64
  pruebas Jest y web 31 vitest en verde; sombra y navegador pendientes sin BD de La Regional; el PL/SQL de las
  POST-QUERY de CONTFIAN sin compilar en BD). FIANZAS: 128 → 59 tareas. CONTFIAN: la generación del contrato Word
  (OLE) pasa a pendiente-humano por decisión del usuario. En PLANFIAN, LOV8, ON-CHECK-DELETE-MASTER de B02 y 8 alertas quedan "no migrado" con su razón (sin uso o
  inalcanzables, comprobado en el código del formulario y de LIBACSEL). HOJAFIAN resuelto (59 filas a mano:
  B01.POST-QUERY e ítem de resumen NCUMULO en la API; LPAD del R.I.F., mensaje sin registro mercantil, CODACREEDOR y
  TASAFIANZA en la web; PRE-INSERT de bloques sin inserción, FR_IMPRIMIR/FR_BORRA, RP2RRO, LOV sin ítem y alertas
  sin uso → "no migrado" con razón). Los CALL_FORM a MANTCLB y ACREE quedan como diferencia en
  `FIANZAS/PENDIENTES.md`. FIANZAS: 0 tareas, `cobertura` 0/0 en los 4; api 66 Jest y web 33 vitest en verde.
  Siguen `verificar` y adaptar la skill `migrar-react` a `TAREAS_IA.json`.
- 2026-12-10 (pendiente de aprobación): skills `migrar-react`/`migrar-apex` sobre lo generado y segundo destino
  `generar --destino apex` (adelanta la parte «segundo destino» de 12f). Piloto formstoreact (MOD_CATEGORIES_FORM,
  MOD_CUSTOMERS_FORM, MOD_ORDERS): `apex validate` + `apex import` sin errores con `scripts/apex.sh subir`; las
  páginas hechas a mano quedaron en `clientes/formstoreact/apex_a_mano/`. FIANZAS (React) regenerado: 0 tareas y
  `cobertura` 0/0 en los 4 formularios. Siguen `verificar` y `aprender`.
- 12d/12f ✔ (2026-12-10, aprobado 2026-12-11): `verificar` y `patrones proponer|promover`. FIANZAS: 32 diferencias,
  todas `pendiente-humano` (31 CONTFIAN WebUtil/contrato Word, 1 HOJAFIAN reporte), `npm run build` api y web ok
  (se añadieron en el piloto 2 `Origen:` que faltaban). formstoreact APEX: `apex validate` ok; CATEGORIES y
  CUSTOMERS en 0 diferencias tras pasar su trazabilidad a `TRAZABILIDAD_<FORM>.md` contra lo generado (los 8 botones
  de cada uno → paginación del listado, `nuevo`, `borrar`/`guardar` del modal; la antigua, de las páginas a mano,
  queda en `apex_a_mano/`); MOD_ORDERS: 35 (31 pendiente-ia, 4 pendiente-humano, sin resolver). Patrón `limpiar_e_ir_a_bloque` (base/aprendidos; @2 tras la revisión: exige al menos una sentencia) promovido desde HOJAFIAN y ampliado a
  mano: La Regional 13.937 → 13.944 triggers reconocidos (68,2 %).
- 12e ✔ (2026-12-11, aprobado 2026-12-11): diseño `docs/superpowers/specs/2026-12-11-extraccion-paquetes-design.md`
  (opción b del error, enfoque 2). Piloto formstoreact ORDERS: `LX_ORDERS` con ORDERS.PRE-INSERT, ORDER_ITEMS.PRE-INSERT
  y ORDER_ITEMS.PRODUCT_ID_FK.WHEN-VALIDATE-ITEM; QUANTITY.WHEN-VALIDATE-ITEM → `sin_sql`, CTRL.TOTALS_BTN →
  `categoria:variable_system`. `lx_paquetes.py` en `APP_DATA`: 28 casos, 0 diferencias. APEX: las 3 tareas conectadas
  en `mod_orders_orders_manual_pkg` (PRE-INSERT en `antes_de_guardar`, WHEN-VALIDATE-ITEM en `validar`, solo si el
  producto cambia), `scripts/apex.sh subir` sin errores, `verificar` MOD_ORDERS 35 → 32 (31 → 28 tareas); sin prueba
  en navegador. La Regional (solo medición, copia temporal de la configuración): 12.969 triggers/unidades en
  `pendiente_ia` → 1.018 extraídos (920 triggers, 98 unidades) en 281 paquetes; descartes: `categoria` 9.086
  (navegación 2.547, interfaz_dinamica 1.911, desconocido 1.870, variable_global 1.126, variable_system 997…),
  `llamada` 1.340 (ALERTA 242, FR_CONFIRMAR 186, FR_COMMIT_FORM 107…), `sin_sql` 893, `unidad_con_items` 340,
  `mensaje` 130, `control_errores` 39, `mensaje_sin_raise` 14, `unidad` 14, `consulta` 3; 92 sin código. Sin compilar.
  Hallazgo previo: `generar` ignora sin avisar una fila a mano con el id en minúsculas.
- Cierre de 12 (2026-12-11): `generar` lee los ids de `TRAZABILIDAD_<FORM>.md` sin distinguir mayúsculas (como
  `cobertura`) y avisa (`AVISO:` en stderr) de las filas a mano cuyo id no está en el plan. `test_bd_viva_coincide_con_fixtures`
  ignora los objetos `MOD_*`/`LX_*` (los crean las migraciones, nunca las semillas) y `test_compila_en_lx_oracle`
  borra lo que crea en `LX_SINT`. Rama `paso-12c` unida a `release/paso-12`.

## 9. Estado actual

- **Siguiente sesión (2026-12-12):**
  1. ~~Alertas modales de FIRMFIAN~~: probadas en el navegador el 2026-12-14 (aprobado): F3 y F4 salen en ventana
     modal con Aceptar, F4 vacía el campo. Fila desechable V-990000102-0 creada y borrada (FIRMANTES_FIANZAS vuelve a 0).
  2. ~~Confirmar en el Forms el alta en B02 de FIRMFIAN con la tabla vacía~~: confirmado por el usuario el 2026-12-14.
     **FIANZAS cerrado (2026-12-14, aprobado).** Estimación calibrada con FIANZAS (§6, 2026-12-14,
     pendiente de aprobación). El siguiente módulo de La Regional queda para después.
  3. ~~Unir `docs-flujo-migracion`~~: unida (PR #1, 2026-12-11).
  4. `verificar --build` (2026-12-14, rama `fianzas-navegador-alertas`): api y web compilan; rc=1 solo por los 60
     `pendiente-humano` conocidos. PR de la rama abierto.
  Servidores React de La Regional: `scripts/react.sh subir La_Regional` (quedaron levantados el 2026-12-11).
  Ya hecho: Pirámide convertida y clasificada (la línea «Siguiente propuesto: Pirámide» del cierre del paso 12 está superada).

- **Migración FIANZAS de La Regional a React (2026-12-11, skill `migrar-react`, en curso):** app nueva en
  `clientes/La_Regional/react/aplicacion/` (API 3120, web 5293; `node_modules` copiados de formstoreact, mismos
  lockfiles). Usuario de prueba `LX_REGIONAL` en `lx-oracle` (sinónimos y grants a CNFACSEL,
  `clientes/La_Regional/react/scripts/usuario_prueba.py`, contraseña `LX_PRUEBA_REGIONAL_PASSWORD`). 123 tareas
  resueltas en `manual/` (0 tareas), `cobertura` 0/0 en los 4, api 69 Jest y web 33 vitest, `verificar --build`
  solo con 60 `pendiente-humano` (contrato Word de CONTFIAN, reporte HOJAFIAN1, herencia de FRMACSEL). Sombra
  HOJAFIAN 29 comparaciones, 0 diferencias; el resto «no cubre» (built-ins de Forms) → `FIANZAS/PRUEBAS.md`.
  SUPUESTO: se agregó `CNFACSEL.FIRMANTES_FIANZAS.STSFIA VARCHAR2(3)` solo en `lx-oracle` (falta en el volcado).
  Plantilla: LOV con buscador (`Popover` + `Command`) y listas con `Select` en lugar de `datalist`/`select`
  nativos (golden regenerado; 276 pruebas Python); tras guardar se recarga toda la pantalla (dos bloques sobre
  la misma tabla se pisaban) y la LOV admite un valor escrito. FIRMFIAN probado en el navegador (F1–F5 sí,
  fila desechable borrada). CONTFIAN, HOJAFIAN y PLANFIAN probados en el navegador (2026-12-11, aprobado escribir):
  filas desechables en CNFACSEL (las de la sombra con POLIZA CodPol/CodProd = FIAN, más CERTIFICADO, CERT_RAMO,
  COBERT_CERT, T_CTTO_FIANZA y T_FIANZA), borradas al terminar (cifras como antes). `PRUEBAS.md`: todo «sí» salvo
  H3 (diferencia aceptada, MANTCLB), P3 y el aviso «No hay Certificado en CERT_RAMO» (inalcanzables: FK activas)
  (C1: la alerta ya es modal, ver abajo). Plantilla corregida: una consulta nueva del maestro (parámetros)
  deja sin fila elegida y vacía los detalles (CONTFIAN B03 seguía con el certificado de la póliza anterior); los
  botones Nuevo/Guardar ya no llevan `aria-label` CREATE_RECORD/COMMIT_FORM (nombre accesible = texto visible).
  Golden regenerado; 276 pruebas Python, web tsc/eslint/33 vitest. Alta en B02 de FIRMFIAN con la tabla vacía confirmada en el Forms (2026-12-14). Después (aprobado): las alertas del Forms son ventanas modales (§6, «Alertas frente a
  MESSAGE»); CONTFIAN `sinFilas` y FIRMFIAN `validar`/`validarItem` pasan a `alerta()`; HOJAFIAN sigue con MESSAGE.
  Servidores: `scripts/react.sh subir La_Regional` o api `npm run start` / web `npm run dev` (puertos 3120/5293).
- **Plantilla React: menú y listado (2026-12-11, rama `docs-flujo-migracion`, pendiente de aprobación):** menú con un
  grupo por módulo de `modulos.yaml` y submódulos como opción desplegable (`generado.ts` ahora es `NavGroup[]`;
  `generar` migra el enganche antiguo de `sidebar-data.ts`; el manifiesto del módulo lleva `submodulo` si lo hay).
  `ListadoRegistros` (misma API `ColumnDef`): filtro de texto, facetas para ítems con lista, orden, «Columnas», menú
  «…» por fila (Editar / Borrar con confirmación); clic en fila = elegir (maestro-detalle). Modal: campos en dos
  columnas y solo Guardar. Golden React regenerado; `test_menu_por_modulo_y_submodulo`. Pruebas Python: 276 pasan.
  Web: `tsc -b`, eslint y `vite build` en verde sobre una copia de formstoreact; probado en el navegador (listado,
  menú «…», modal). Sin probar en un maestro-detalle real (formstoreact no tiene; FIANZAS sin app React local).
- **Cierre del paso 12 (2026-12-11):** corregido el fallo silencioso de `generar` con ids en minúsculas (y aviso de
  ids que no están en el plan); `test_bd_viva_coincide_con_fixtures` vuelve a pasar con la BD levantada.
  Pruebas Python: 275 pasan, 0 omitidas (BD levantada). `paso-12c` unida a la rama `release/paso-12`.
  Siguiente propuesto: Pirámide (% reconocido, VM 12.2.1.19).
- **Paso 12e (rama `paso-12c`, aprobado 2026-12-11):** extracción a paquetes `LX_<FORM>` (§6, §8).
  Pruebas Python: 273 pasan; `test_bd_viva_coincide_con_fixtures` falla con la BD levantada (motivo previo, y ahora
  también por `LX_PRODUCTOS`, `LX_SEQ`, `PKG_LX` y `LX_SINT_PKG` en `LX_SINT` y `LX_ORDERS` en `APP_DATA`).
- **Pasos 12b–12f (rama `paso-12c`, aprobados 2026-12-11):** `verificar`, `patrones proponer` y
  `patrones promover` (ver §6 y §8). Pruebas Python: 237 pasan; `test_bd_viva_coincide_con_fixtures` falla con la BD
  levantada (motivo abajo, previo). Siguiente: 12e (extracción a paquete).
- **Etiquetas de botones APEX (2026-12-10):** `nuevo`/`borrar`/`guardar` llevan el texto del botón del Forms cuyo
  WHEN-BUTTON-PRESSED *empieza* por CREATE_RECORD / DELETE_RECORD / COMMIT_FORM (del bloque; si no, el texto común
  del formulario; si no hay uno solo, el nombre del built-in). formstoreact: ADD NEW / DELETE / SAVE en las 7 páginas.

- **BD de La Regional importada (2026-12-09, local):** el único `.dmp` es un `exp` clásico V10.01 (BD origen 10.2,
  WE8MSWIN1252, export por usuario de un esquema de configuración de 2007) → esquema `CNFACSEL` en tablespace
  propio de `lx-oracle`. `db-extraer` → `clientes/La_Regional/convertidos/bd/` (incluido por `armar_entrada.sh`).
  `planificar` contrasta ahora los tipos con la BD (`tipo_verificado`); en FIANZAS 99 coinciden, 10 difieren
  (longitudes) y 1 columna no está en el volcado; cifras generado/IA/humano sin cambio.
  `test_bd_viva_coincide_con_fixtures` falla con la BD levantada porque `APP_DATA` tiene paquetes `MOD_*` de los
  pilotos APEX/React que no están en el fixture (previo a la importación).

- **Paso 12c (2026-12-09, rama `paso-12c`, pendiente de aprobación):** `planificar` (537 planes de La Regional en
  1,3 s) y `generar --destino react`. Piloto FIANZAS (4 formularios, 455 ids): generado 66,2 %, pendiente-ia 28,8 %
  (128 tareas), pendiente-humano 5,1 %; `cobertura` 0/0 en los 4; api `npm run build` + 53 pruebas Jest, web
  `npm run build` + 28 pruebas vitest en verde. Sin BD de La Regional: modo sombra y prueba en navegador con datos
  pendientes. Pruebas Python: 195 pasan, 1 omitida.

- Último paso cerrado: **10 (informes por módulo y estimación)**, 2026-12-05, aprobado.
  Siguiente: primer cliente (validar reportes con XML real de rwconverter, ver abajo; calibrar complejidad y
  `estimacion.yaml` con horas reales).
- Pruebas: `.venv/bin/pytest -q` → 108 pasan (2026-12-05, paso 11 tareas 1–4).
- **Paso 11 (migración a APEX) en curso** (plan `docs/superpowers/plans/2026-12-05-migracion-apex.md`).
  Tarea 1 (entorno): APEX 26.2.0 + ORDS 26.3.2 + SQLcl 26.3.2 instalados, workspace `LX_MIGRA`
  (`docs/guia-apex-local.md`). `lx-oracle` recreado con la imagen completa (aprobado por el usuario 2026-12-05;
  semillas recargadas). `test_bd_viva_coincide_con_fixtures` ahora ignora los nombres `SYS_Cnnn` (cambian al
  recrear la BD).
  Tarea 3: comando `cobertura`. Tarea 4: motor `apex/`, skill `migrar-apex`. Las reglas `deny` de
  `.claude/settings.json` sobre `clientes/**` siguen puestas: quitarlas lo hace el usuario (la skill necesita leer
  modelo y convertidos del cliente).
  Tarea 2 (referencia APEXlang): app 900 `LX Referencia` en `LX_MIGRA` (asistente + páginas escritas en APEXlang,
  importadas y reexportadas) en `apex/referencia/` con `LEEME.md`; ciclo export/validate/import verificado.
  Cambios en la BD local: rol `LX_VENTAS` (concedido a APP_DATA), `GRANT SELECT ON SYS.DBA_ROLE_PRIVS TO APP_DATA`,
  orden 3 pasada a `Confirmed` por la prueba.
  **Sin App Builder (decisión del usuario 2026-12-05):** la migración crea todo en archivos APEXlang y lo entra con
  `apex import`; la app del cliente nace de `apex/plantillas/aplicacion/` (esqueleto de la 900; verificado: app 990
  `LX Plantilla` importada y su login responde). La salida de escape ya no arma páginas en el App Builder.
- Limpieza 2026-11-27: borrados `convertidos/`, cachés de Python/pytest y en la VM todas las carpetas de prueba
  (`/u01/prueba_*`, `cliente_x`, `entrada_conversion`, `salida_conversion`, `herramienta`); en `/u01` solo quedan
  `app/` e `instaladores/`. Fixtures y golden intactos.
- Ejercicio formstoreact (2026-12-05, `docs/guia-prueba-local.md`): 6 `.fmb` → frmf2xml en la VM (`/u01/lx`, usuario
  `oracle` vía `ssh forms-vm-oracle`; `mario` no escribe en `/u01`) → XML idénticos a `../muestras-xml`; `db-extraer`
  APP_DATA (23 objetos); `todo` sin errores, `validar-modelo` OK, `comparar` con `--sin-cache` sin diferencias.
  Guía corregida: crear `/u01/lx` antes de `scp` y copiar `convert/*` (no `convert/`).
- Runtime de Forms para grabar el "antes" (2026-12-05): `docs/guia-forms-runtime.md` **ejecutada de punta a punta y
  corregida**; la cafetería corre en Forms 12.2.1.4 real y el usuario la vio funcionar.
  - VM: Infrastructure (`V983368-01.zip` de edelivery) + Forms and Reports Deployment en `fmw_runtime`; RCU (7 esquemas
    `FORMS_*`) en el contenedor `lx-formsrepo` de la Mac (:1523, Oracle 23ai, sin plan B); dominio `forms_domain` con
    AdminServer :7001 y WLS_FORMS :9001; alias `APPDB` → `lx-oracle` (:1522); 6 secciones en `formsweb.cfg`
    (`cafeteria`, `orders`, `categorias`, `clientes`, `empleados`, `productos`).
  - Los 6 `.fmx` compilan sin avisos contra `APP_DATA`. Copia de demostración de `MAIN_MENU` (solo en
    `/u01/lx-runtime/trabajo`): sin rutas `D:\dp_project\` y con los 6 botones traducidos del árabe al inglés
    (Customers, Categories, Employees, Products, Exit, Orders; únicos textos árabes de los 6 formularios); copia árabe
    en `MAIN_MENU_fmb.arabe.xml`. Originales intactos.
  - Mac: `~/forms-cliente/` con `frmsal.jar`, Zulu 8 arm64 (tar.gz verificado por SHA-256, sin instalar ni `sudo`) y
    `abrir.sh [config]` (abre el túnel :9001 si falta y lanza FSAL).
  - Correcciones a la guía (hechos en §5): `_JAVA_OPTIONS` en `env.sh`, `-ignoreSysPrereqs`, sin `WLS_RUNTIME`,
    `default.env` de plantilla y config real del servlet, ruta de `fmrweb.res`, `grep` de `CALL_FORM`, contraseña de
    `APP_DATA` (`secretos.env` tenía otra: `ORA-01017`), Java 8 para FSAL.
  - Los servidores no arrancan solos: tras reiniciar la VM o la Mac, seguir §14 de la guía ("Apagar y encender todo": scripts `/u01/lx-runtime/encender.sh` y `apagar.sh` en la VM, `utmctl` para la VM, `colima stop` para liberar la Mac; apagado manual y encendido con `~/forms-cliente/encender.sh` verificados el 2026-12-05).
  - Atajos en la Mac (2026-12-05): `~/forms-cliente/encender.sh` (Colima + BD → VM → túnel de Colima si la VM no
    llega a :1522/:1523 → `encender.sh` de la VM) y `apagar.sh` (FSAL → WebLogic → VM con `--request` → BD + Colima).
    `encender.sh` ejecutado desde todo apagado el 2026-12-05: terminó con `LISTO: el servlet responde 200`.
    `apagar.sh` sin ejecutar todavía.
  - Sin verificar: tecla de función con `fmrweb_utf8.res` (SUPUESTO), desinstalación (§16 de la guía), grabación de
    videos.
- Paso 9: probado con una entrada sucia (vacíos de cada tipo, basura, binario y XML truncados, JSON roto/ajeno,
  cp1252 declarado UTF-8, `.pld` CRLF + cp1252 + `CALL_FORM` con ruta Windows, carpetas con espacios y `ñ`, enlace
  roto): 12 errores registrados, 4 artefactos correctos, CLI rc=1, segunda ejecución idéntica. Sintéticos + BD +
  muestras XML + binarios: 28 archivos sin errores, caché vs `--sin-cache` sin diferencias en toda la salida, 55 JSON
  válidos. Rendimiento en §6.
- Paso 8: `analysis/grafo.py`, `analysis/complejidad.py`, `analysis/modulos.py`, `render.py` + `templates/*.j2`,
  `data/complejidad.yaml`, `config/modulos.ejemplo.yaml`, `tests/test_salidas.py`. `analizar`/`todo --modulos` activos.
  Probado: sintéticos+BD+muestras (54 artefactos, 0 errores), dos ejecuciones (caché y `--sin-cache`) idénticas byte a
  byte fuera de `reporte_ejecucion.json`; 30 binarios solos sin errores. Golden: solo cambió `SINT_LIB.adjuntada_por`.
- Pendiente: pesos de complejidad sin calibrar con un sistema real.
- Paso 7: `extractors/ros.py`, `extractors/binario.py` (`ExtractorBinario`, tipos fmb/mmb/olb/pll), `merge.py`
  (reemplaza `_resolver_duplicados`), `tests/test_binario.py`, `tests/test_merge.py`. `analizar --binarios` eliminado.
  Probado sin errores sobre 29 binarios (10.1.2, 11.1.2, 12.2.1.4): todos los triggers/unidades con código salvo
  uno de QAFE_FORM2. Formulario sonda en `tests/fixtures/sinteticos/` (la copia de la VM se borró).
- Sin verificar (binarios): enumeraciones de 10g/11g fuera de ItemType 7/9 y DataType 1/2, flujo de objetos no
  contiguo en módulos muy grandes, índice de código de 2 bytes (>255 objetos), juegos de caracteres distintos de
  1/560/873, .mmb/.olb/.pll reales de un cliente.
- Paso 6: `extractors/db.py` (`db-extraer` + `ExtractorBd`), `plsql/unidades.py` (delimitación movida desde `pld.py` +
  variables de paquete), `analysis/riesgos.py`, `docker/` (contenedor `lx-oracle` levantado; semillas AWS + LX_SINT
  cargadas sin errores salvo `FNC_INVALIDA`, inválida a propósito). Usuario de solo lectura `LX_LECTOR`
  (`CREATE SESSION`, `SELECT ANY DICTIONARY`). Credenciales en `.env` (generadas al azar).
- Colima: el reenvío de puertos de Lima está caído en esta Mac; para usar la BD local abrir el túnel SSH de §5.
- Sin verificar: diccionario de 11g/12c/19c (vistas, LONG, `SEARCH_CONDITION`), usuario con solo ALL_*, esquemas
  grandes (rendimiento de ALL_SOURCE), objetos con nombres entre comillas o minúsculas.
- `extractors/reports_xml.py` (`ExtractorReportsXml`): `<report>` → `Reporte` (`reporte:<NAME>`). Supuestos a verificar con el primer
  XML real: nombres de etiquetas/atributos, grupos de una consulta encadenados (cortes), `listOfValues/listItem`, `programUnits`.
  Columnas de nivel reporte → grupo `REPORTE` sin consulta. Sin modelar: `parameterForm`, filtros de grupo, librerías adjuntas.
- `extractors/pld.py` (`ExtractorPld`, registrado en `EXTRACTORES`): `.pld` → `Libreria` (`libreria:<NOMBRE DEL ARCHIVO>`),
  unidades con tipo, línea y código analizado; nombres de subprogramas de paquetes cuentan como llamadas locales.
  Código fuera de unidades, directivas desconocidas, unidad sin END o codificación no UTF-8 → `no_extraido` + confianza media.
- Paso 3: `extractors/forms_xml.py`, `plsql/lexer.py`, `plsql/analyzer.py`, `data/builtins.yaml` (ver §8).
- Golden en `tests/golden/{sinteticos,muestras}` (sinteticos incluye `libreria/`). Dos ejecuciones → `comparar` sin diferencias.
- Sin verificar: formato de versión de 11g/14c (`version_legible`, SUPUESTO), `.olb`/`.mmb`/`.pld` reales de un cliente,
  `.pld` de rwconverter, `.pld` generado con NLS_LANG no UTF-8 y bytes fuera de cp1252.
- Pruebas: `.venv/bin/pytest -q` → 92 pasan (2026-11-27), incluida la prueba en vivo contra `lx-oracle` (se omite si no está).


- **Pendiente (con el primer cliente): validar el paso 5 con XML real de rwconverter.**
  Reports no estaba instalado en la VM y se decidió no instalarlo para esto. **Novedad 2026-12-05:** el runtime
  de Forms instaló también Reports (`fmw_runtime/bin/rwconverter`), así que se podría generar un XML real de
  rwconverter en la VM con un `.rdf` que tenga licencia; no se ha probado. Al recibir el primer XML real
  generado por `convertir.py` en el entorno del cliente:
  1. Compararlo contra `tests/fixtures/sinteticos/reportes/SINT_REP.xml` (etiquetas, atributos,
     grupos encadenados, `listOfValues/listItem`, `programUnits`, layout, `parameterForm`).
  2. Ajustar `extractors/reports_xml.py` y quitar las marcas `SUPUESTO` que se confirmen.
  3. Agregar el XML real (anonimizado y con permiso del cliente) a los fixtures o, si no se puede,
     un sintético corregido con su formato real.
  4. Regenerar los golden y actualizar §5 (rwconverter: formato y si requiere `userid`).

- **Paso 12a (2026-12-09): `convertir` + `todo` de La Regional y Pirámide.**
  - La Regional (Forms 10.1.2.0.2): 1.010 archivos → fmb 635 ok / 8 error, mmb 4/0, pll 16/0, olb 1/1, rdf 345 sin
    herramienta (no se intentó). Errores: `Ecesfac3.fmb` y `objlib60.olb` guardados con Forms 6i (60053503) →
    "Failed to load"; `ctarest`, `modcom` (forms) y `macondin` (forms_inv) → SIGSEGV de la JVM de frmf2xml con XML
    truncado (el extractor lo recupera con confianza media + `no_extraido`); `autoriza`, `cargamas`, `logpoliza`,
    `mopintma` → XML completo pero "Object group child X has no real object" (objetos subclasificados de un `.olb`
    ausente; el modelo queda con confianza alta sin marcarlo). 0 U+FFFD.
  - `todo`: 663 archivos, 0 errores, 645 artefactos (624 formularios, 16 librerías, 4 menús, 1 .olb), 18 fusiones por
    `id` (los 5 homónimos forms/forms_inv y 13 pares de archivos distintos con el mismo nombre interno, p. ej.
    `cheq_dev`/`chqdev`, `resvida`/`resvidaant`). `validar-modelo`: 646 válidos. Propuesta automática: 527 módulos
    (casi todos de 1 formulario). Detalle menor: el aviso de fusión de MANTRAPRO muestra `manrapro_fmb.xml` dos veces
    porque `mantrapro_fmb.xml` (idéntico) salió de la caché con el origen del primero.
  - Pirámide: los 3 `.fmb` guardados con Forms **12.2.1.19** → frmf2xml 12.2.1.4 da "Failed to load fmb" (no es por
    librerías: se probó con FORMS_PATH de La Regional); el lector binario tampoco los lee. Resuelto el 2026-12-11 con Forms 12.2.1.19 en la VM (ver abajo).
  - Salidas en `clientes/<cliente>/convertidos` y `clientes/<cliente>/salida`; `/u01/lx/<cliente>` borrado en la VM.

- **2026-12-09 (cont.): corrección del extractor, alcance y módulos de La Regional** (aprobado por Mario).
  - Esquema 1.4.0 (`hereda_de`), `herencia.py`, forms_xml v4, clave de caché con ruta; `tests/test_herencia.py` +
    `tests/fixtures/herencia/` (sintéticos escritos a mano con el formato verificado); golden regenerados (cambios esperados:
    `schema_version` y `hereda_de: null`; revisados por contenido, sin diff porque el proyecto no está en git). `pytest -q`: 135 pasan, 1 omitida.
  - Alcance: `clientes/La_Regional/config/excluir.txt` + `armar_entrada.sh` (arma `entrada/` con enlaces simbólicos
    a `convertidos/`): solo `forms/` (sin `forms_inv/`), `menus/` y `librerias/`; sin `*ant`; 10 pares con el mismo
    nombre interno elegidos PROVISIONALMENTE (pendiente de Mario; las fechas de los .fmb son de la copia y no sirven).
  - `todo` con `--modulos clientes/La_Regional/config/modulos.yaml`: 558 archivos, 0 errores, 0 fusiones, 559
    artefactos válidos. Herencia: 3.067 resueltos desde el padre, 92 vacíos en el padre, 3 sin resolver. 4
    formularios marcados por objetos de grupo ausentes (AUTORIZA, CARGAMAS, LOGPOLIZA, MOPINTMA). `comparar` con
    una segunda ejecución sin caché: sin diferencias. 16 módulos de negocio; 44 formularios en SIN_ASIGNAR.

- **2026-12-11: Forms 12.2.1.19 en la VM** (aprobado por Mario).
  - Instalado en silencio un segundo Oracle Home (`fmw19`, Standalone Forms Builder, JDK 8u513) junto al 12.2.1.4,
    que queda intacto; instancia con `config_builder.sh autoconfig formBuilderInstance=…`. Primer intento: SIGILL de
    la JVM 8u513 bajo emulación → se repitió con `_JAVA_OPTIONS="-XX:UseAVX=0 -XX:-TieredCompilation"` (ya conocido
    del runtime). Quedan 13 GB libres en la VM.
  - frmf2xml 12.2.1.19: los 3 `.fmb` de Pirámide convierten (antes "Failed to load fmb"); con los 6 de formstoreact
    el XML es idéntico al de 12.2.1.4 salvo `version="122011900"`. `todo` sobre los 3 de Pirámide: 0 errores,
    confianza alta, `validar-modelo` OK; herencia sin resolver de `FRMACSEL`/`STDACSEL` (faltan sus `.fmb`/`.olb`).
  - La Regional, módulo FIANZAS (CONTFIAN, FIRMFIAN, HOJAFIAN, PLANFIAN, guardados con 12.2.1.4, `FORMS_PATH` =
    `fuentes/librerias`): frmf2xml 12.2.1.19 sin avisos y XML idéntico al de `convertidos/` salvo `version`.
  - Pirámide completo con `convertir.py` + `env.sh` de 12.2.1.19: 3 ok, 0 con problemas → `clientes/piramide/convertidos`
    (`version_herramienta` del manifiesto dice "12.2.1" para 12.2.1.4 y 12.2.1.19: no las distingue). `todo`: 3 archivos,
    0 errores, 4 artefactos válidos. `clasificar` (sin `--cliente`): triggers 55,2 % reconocidos (13,3 % de las líneas),
    unidades 6,1 % (5,3 %). `/u01/lx/piramide` borrado en la VM.
  - frmcmp_batch 12.2.1.19 vía `convertir.py`: `libacsel.pll` de La Regional → `.pld` idéntico byte a byte al de 12.2.1.4.
  - Decisión (Mario): una sola versión del Builder. 12.2.1.4 desinstalado (`deinstall.sh -silent`, rc 0; restos de
    `fmw` y la instancia `forms_builder` borrados); `.bashrc`/`.bash_profile` de `oracle` apuntan a `fmw19`, JDK 8u513 y
    `_JAVA_OPTIONS` (respaldos `*.antes_12219`). Verificado en sesión normal: `convertir.sh` con los 6 `.fmb` de
    formstoreact → 6 ok, XML iguales a `../muestras-xml` salvo `version`. El runtime (`fmw_runtime`, 12.2.1.4, JDK
    `jdk8` = 8u202) no cambia: su `env.sh` es independiente y el servlet siguió respondiendo 200. 16 GB libres.

- **Paso 12b (2026-12-09): motor de firmas, catálogo y `clasificar`** (pendiente de aprobación).
  - `src/legacy_extractor/patrones/` (firma, catalogo, clasificar), subcomando `clasificar`, catálogo en
    `patrones/` (34 patrones: base 21, acselx 13; cada uno con su caso sintético). Pruebas `test_firma`,
    `test_patrones`, `test_clasificar`; `pytest -q` verde.
  - La Regional (`clasificar clientes/La_Regional/salida --cliente clientes/La_Regional/config`, ~5 s): triggers
    68,2 % reconocidos (32,9 % de las líneas), unidades 52,0 % (37,6 %). Determinista (dos ejecuciones idénticas).
    Muestras de 20 coincidencias: 3 falsos positivos en la primera (corregidos con restricciones de ítem), 0 en
    la segunda. Diseño §12 actualizado con las decisiones de Mario. Siguiente: 12c (no iniciado).
