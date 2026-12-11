# Máquina con Oracle Forms (fase convertir)

La fase **convertir** necesita las herramientas de Oracle, que solo existen para x86_64 (Linux o
Windows). Puede ser el servidor del cliente o una VM propia. `convert/convertir.py` es un único
archivo: solo biblioteca estándar, compatible con Python 3.6.

## VM de referencia (verificada)

| Elemento | Valor |
|---|---|
| Hipervisor | UTM en la Mac (emulación x86_64) |
| Sistema | Oracle Linux 8.9 x86_64 |
| Oracle | Forms 12.2.1.19 **Standalone Forms Builder** (sin WebLogic, sin Reports, sin BD); hasta 2026-12-11 fue 12.2.1.4 |
| JDK | 8u513 en `/u01/app/oracle/product/jdk1.8.0_513` (el runtime de Forms usa aparte 8u202 en `jdk8`) |
| `ORACLE_HOME` | `/u01/app/oracle/product/fmw19` |
| Instancia de Forms | `/u01/app/oracle/config/forms_builder_19` |
| `_JAVA_OPTIONS` | `-XX:UseAVX=0 -XX:-TieredCompilation` (en `.bashrc`; sin esto la JVM da SIGILL en la emulación) |
| Python | `/usr/bin/python3` 3.6.8 (el del sistema) |
| Paquetes extra | `motif` (`libXm.so.4`) y `libXp` (`libXp.so.6`), del repositorio `ol8_appstream` |

Con esta VM se verificaron frmf2xml (.fmb/.mmb/.olb → XML), frmxml2f (XML → binario, para
fixtures) y frmcmp_batch (.pll → .pld).

**Forms 12.2.1.19 (2026-12-11).** Reemplazó a 12.2.1.4, que no abre los módulos guardados con
12.2.1.19 ("Failed to load fmb"); 12.2.1.4 se desinstaló con `oui/bin/deinstall.sh -silent`.
`.bashrc` y `.bash_profile` de `oracle` ya cargan 12.2.1.19; `forms_builder_19/env.sh` hace lo
mismo para una sesión que no los lea. Instalación, en silencio y sin GUI:

```bash
export _JAVA_OPTIONS="-XX:UseAVX=0 -XX:-TieredCompilation"   # sin esto la JVM 8u513 da SIGILL en UTM
./fmw_12.2.1.19.0_fr_linux64.bin -silent -responseFile forms19.rsp \
  -invPtrLoc /u01/app/oracle/product/fmw_runtime/oraInst.loc \
  -jreLoc /u01/app/oracle/product/jdk1.8.0_513 -ignoreSysPrereqs
# forms19.rsp: ORACLE_HOME=.../fmw19, INSTALL_TYPE=Standalone Forms Builder, DECLINE_SECURITY_UPDATES=true
/u01/app/oracle/product/fmw19/forms/common/bin/config_builder.sh autoconfig \
  formBuilderInstance=/u01/app/oracle/config/forms_builder_19
```

frmf2xml 12.2.1.19 sobre los 6 `.fmb` de `../muestras-xml` da XML idénticos a los de 12.2.1.4
salvo `<Module version="122011900">`. frmcmp_batch 12.2.1.19 (`libacsel.pll` de La Regional): `.pld` idéntico.

Ninguna de las dos instalaciones de Builder tiene rwconverter (el runtime `fmw_runtime` sí, sin probar): los `.rdf` deben convertirse
en una instalación con Oracle Reports 12.2.1.x (la del cliente). Reports 14c no existe
(ver `context.md` §5).

## Variables de entorno

| Variable | Valor | Por qué |
|---|---|---|
| `FORMS_INSTANCE` o `FORMS_BUILDER_HOME` | carpeta de la instancia | `convertir.py` busca `frmf2xml.sh` y `frmcmp_batch.sh` en `<var>/bin` antes que en `PATH` |
| `FORMS_API_TK_BYPASS` | lo fija `convertir.py` (`TRUE` si no está definida) | sin `DISPLAY` (sesión SSH) |
| `TERM` | lo fija `convertir.py` (`vt220`) | `frmcmp_batch` en Linux; si no, FRM-91500 |
| `FORMS_PATH` | carpetas con las librerías y .olb | para resolver referencias al convertir |
| `NLS_LANG` | lo fija `convertir.py` | conserva idioma y territorio y fuerza `AL32UTF8`; además `LC_ALL=C.UTF-8` |
| `LX_FRMF2XML`, `LX_FRMCMP`, `LX_RWCONVERTER` | opcional | ruta explícita de cada herramienta |
| `LX_RW_USERID` | opcional | `usuario/clave@bd` para rwconverter si lo pide (SUPUESTO); va en un archivo temporal, nunca en la línea de comandos |

**Juego de caracteres (importante).** Con un locale inválido (por ejemplo `LC_CTYPE=UTF-8`
reenviado por SSH desde macOS) Java queda en ASCII y frmf2xml cambia todo carácter no ASCII por
`U+FFFD`, cualquiera que sea `NLS_LANG`. `convertir.py` fija `NLS_LANG=…AL32UTF8` y
`LC_ALL=C.UTF-8`; el extractor marca con `no_extraido` los textos con `U+FFFD`.

## Uso

```bash
scp -r convert/ usuario@maquina:/u01/lx/
ssh usuario@maquina
cd /u01/lx
./convertir.sh --entrada /ruta/fuentes --salida /ruta/convertidos --dry-run   # ver qué haría
./convertir.sh --entrada /ruta/fuentes --salida /ruta/convertidos             # convertir
```

En Windows: `.\convertir.ps1 --entrada C:\fuentes --salida C:\convertidos` (SUPUESTO: no probado
en Windows).

| Opción | Efecto |
|---|---|
| `--dry-run` | lista las conversiones sin ejecutarlas |
| `--timeout N` | segundos máximos por archivo (600) |
| `--forzar` | reconvierte aunque el manifiesto diga que no cambió |

Qué hace:

- `.fmb/.mmb/.olb` → `frmf2xml OVERWRITE=YES` → `<nombre>_fmb.xml` (`_mmb.xml`, `_olb.xml`).
- `.pll` → `frmcmp_batch module_type=LIBRARY script=YES logon=NO batch=YES` → `<nombre>.pld`.
- `.rdf` → `rwconverter batch=yes stype=rdffile dtype=xmlfile` → `<nombre>_rdf.xml`.
- Copia cada módulo a `<salida>/.trabajo/` y ejecuta ahí: **no escribe en las carpetas del cliente**.
- Respeta la estructura de carpetas; stdout/stderr de cada archivo en `<salida>/logs/`.
- `manifest_conversion.json` (hash, tamaño, herramienta, versión, estado): permite reanudar; un
  archivo ya convertido con el mismo sha256 no se vuelve a convertir.
- El éxito se detecta porque la herramienta dejó su archivo, no por el código de salida
  (frmcmp_batch devuelve 0 siempre; frmf2xml devuelve 0 si el archivo no existe).

## Cuidados

- Trabajar siempre sobre **copias**: abrir un `.fmb` 11g en Forms 12c y guardarlo lo convierte a 12c.
- No recompilar los fuentes con `compile_all=yes` antes de convertir: mueve el texto de los triggers.
- Si no hay máquina con Oracle, `analizar` lee los binarios directamente (extractor heurístico,
  confianza media o baja, sin `.rdf`). Ver [LIMITACIONES.md](LIMITACIONES.md).
