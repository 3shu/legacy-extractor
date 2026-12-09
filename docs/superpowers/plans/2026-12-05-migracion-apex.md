# Migración Forms → APEX (paso 11) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un motor de migración a Oracle APEX 26.2 (skill de IA + guía + equivalencias + verificación de cobertura) probado con el piloto formstoreact (CATEGORIAS, ORDERS, MAIN_MENU).

**Architecture:** El extractor sigue igual (determinista). `apex/` guarda el motor (guía, equivalencias, ejemplos APEXlang reales, plantillas); `.claude/skills/migrar-apex/SKILL.md` es la skill que lo usa. La skill escribe paquetes PL/SQL y APEXlang en `clientes/<c>/apex/`, valida e importa con SQLcl en `lx-oracle` (APEX 26.2 + ORDS). Un único código nuevo en el extractor: `cobertura`, que comprueba que la trazabilidad cubre todos los elementos del formulario.

**Tech Stack:** Oracle APEX 26.2, ORDS ≥ 26.1.1, SQLcl ≥ 26.1 (Java 27 ya instalado), `gvenzl/oracle-free:23-slim` (`lx-oracle`), Python 3.13 + pytest (sin dependencias nuevas).

**Spec:** `docs/superpowers/specs/2026-12-05-migracion-apex-design.md`

## Global Constraints

- **Cada descarga o instalación (APEX, ORDS, SQLcl) se pide al usuario antes de hacerla** (regla del proyecto).
- Si `gvenzl/oracle-free:23-slim` no admite APEX: detenerse y preguntar; **no recrear `lx-oracle`** (borraría APP_DATA).
- Si APEXlang (`apex export -exptype apexlang`, `apex validate`, `apex import`) no funciona como en la documentación: detenerse y decidir con el usuario; no pasar a otro enfoque.
- `../formstoreact` y `../sample-oracleforms-to-angular-main` son de solo lectura: se copia, no se modifica.
- Credenciales solo en `.env` (variables `LX_*`), documentadas en `.env.example`.
- Documentación, mensajes y comentarios en español; claves JSON en español.
- Principios de migración: la BD es la fuente de verdad (los paquetes se invocan, no se reescriben); fase 1 = replicar, no mejorar; cada regla con comentario `-- Origen: <trigger o unidad del .fmb>`.
- Nada se da por migrado sin importarlo y abrirlo; todo elemento del formulario aparece en la trazabilidad con destino o "no migrado + razón".
- Autenticación de la aplicación: cuentas de BD ("Database Accounts").
- El proyecto no es un repositorio git: no hay pasos de commit.
- Al cerrar el paso: `.venv/bin/pytest -q` en verde y `context.md` §9 actualizado; detenerse y esperar aprobación.

## Review Focus

1. Dos triggers con el mismo nombre y ámbito que solo difieren en `ejecucion` (`before`/`after`) → `cobertura` no debe colapsarlos en silencio: el id incluye la ejecución si no es nula. Prueba en Task 3.
2. Fila de `TRAZABILIDAD.md` con un id que no existe en el modelo (errata) → se informa como sobrante y la salida es 1, no se ignora. Prueba en Task 3.
3. Archivo del modelo que no es formulario ni menú (librería, reporte) → mensaje claro y salida 2, no excepción. Prueba en Task 3.
4. Ids escritos en minúsculas en la trazabilidad → se comparan en mayúsculas (Forms no distingue). Prueba en Task 3.
5. Fila sin el id entre comillas invertidas en la primera celda → no cuenta (el elemento aparece como faltante, que es lo seguro). Prueba en Task 3.

---

### Task 1: Entorno APEX local (APEX 26.2 + ORDS + SQLcl)

**Files:**
- Modify: `docker/compose.yaml` (servicio `ords`)
- Create: `docker/apex/instalar_apex.sh` (instala APEX en FREEPDB1 desde el zip montado, idempotente)
- Modify: `.env.example` (`LX_APEX_ADMIN_PASSWORD`, `LX_APEX_WORKSPACE=LX_MIGRA`, `LX_APP_DATA_PASSWORD`, `LX_ORDS_PUERTO`)
- Create: `docs/guia-apex-local.md`
- Modify: `context.md` §3 (tabla de entorno) y §5 (hechos verificados)

**Interfaces:**
- Produces: APEX 26.2 en `lx-oracle`/FREEPDB1; ORDS en `http://localhost:<LX_ORDS_PUERTO>/ords/`; workspace `LX_MIGRA` con esquema de análisis `APP_DATA`; `sql` (SQLcl) en el PATH o ruta fija documentada en la guía; conexión SQLcl `APP_DATA@localhost:1522/FREEPDB1`.

- [ ] **Step 1: Pedir aprobación de descargas.** Mostrar al usuario: `apex_26.2.zip` (o `apex-latest.zip`) de oracle.com, imagen ORDS de `container-registry.oracle.com/database/ords` (etiqueta ≥ 26.1.1), zip de SQLcl ≥ 26.1. Leer antes la guía de instalación de APEX 26.2 (requisitos de BD) y la página de la imagen ORDS (si instala APEX sola). No seguir sin el sí.
- [ ] **Step 2: Comprobar requisitos en `slim`.** `SELECT comp_id, status FROM dba_registry` y `SELECT * FROM v$option` contra FREEPDB1; comparar con los requisitos de la guía de APEX. Si falta algo obligatorio → **detenerse y preguntar**.
- [ ] **Step 3: Instalar APEX** con `docker/apex/instalar_apex.sh` (zip fuera del proyecto, montado en solo lectura). Verificación: `SELECT version_no FROM apex_release` → `26.2.*`.
- [ ] **Step 4: ORDS** en `docker/compose.yaml`, misma red que `lx-oracle`. Verificación: `curl -s -o /dev/null -w '%{http_code}' http://localhost:<puerto>/ords/` → `200` o `302` (por el túnel si el reenvío de Colima sigue caído).
- [ ] **Step 5: Workspace** `LX_MIGRA` sobre `APP_DATA` y usuario administrador del workspace (contraseñas de `.env`). Verificación: entrar al App Builder en el navegador.
- [ ] **Step 6: SQLcl.** Verificación: `sql -v` ≥ 26.1 y `sql APP_DATA/...@localhost:1522/FREEPDB1` con `apex list` sin error.
- [ ] **Step 7: Sin regresiones.** `.venv/bin/pytest -q` (incluida `test_bd_viva_coincide_con_fixtures`) en verde; el Forms de la VM sigue abriendo ORDERS contra `APPDB`.
- [ ] **Step 8: Documentar** `docs/guia-apex-local.md` (encender/apagar, puertos, túnel) y los hechos en `context.md` §3/§5 con certeza A.

### Task 2: Aplicación de referencia y verificación de APEXlang (puerta)

**Files:**
- Create: `apex/referencia/apexlang/` (exportación APEXlang de la app de referencia)
- Create: `apex/referencia/LEEME.md` (qué patrón muestra cada página, con su ruta en el export)
- Modify: `context.md` §5 (comandos SQLcl de APEXlang verificados)

**Interfaces:**
- Consumes: entorno de Task 1.
- Produces: app de referencia id `900` (alias `LX_REFERENCIA`) en `LX_MIGRA`; ejemplos `.apx` por patrón que la skill copia; comandos verificados `apex export -applicationid <id> -exptype apexlang`, `apex validate -input <dir>`, `apex import -input <dir>`.

- [ ] **Step 1: Crear con el App Builder** (sobre tablas de APP_DATA) una página por patrón de spec §7: formulario de un registro, Interactive Grid, maestro-detalle (IG + IG), LOV compartida con retorno, validación PL/SQL que llama a un paquete, proceso de página, dynamic action, página modal con parámetros, menú de navegación, esquema de autorización por rol de BD, autenticación "Database Accounts". Lo hace el usuario o Claude in Chrome con el usuario mirando.
- [ ] **Step 2: Exportar** con `apex export -applicationid 900 -exptype apexlang` a `apex/referencia/apexlang/`. Verificación: existen archivos `.apx` y carpeta `f900/`.
- [ ] **Step 3: Probar el ciclo.** Cambiar a mano en el `.apx` el título de una región → `apex validate -input apex/referencia/apexlang` sin errores → `apex import -input ...` → el título nuevo se ve en el navegador. Introducir un error a propósito (propiedad inexistente) → `apex validate` lo informa. Comprobar que no se puede importar una página suelta.
- [ ] **Step 4: Puerta.** Si cualquier punto del Step 3 no funciona como dice la documentación → **detenerse y decidir con el usuario**. Si funciona: anotar los comandos exactos en `context.md` §5 y escribir `apex/referencia/LEEME.md`.

### Task 3: Comando `cobertura` (trazabilidad completa)

**Files:**
- Create: `src/legacy_extractor/cobertura.py`
- Modify: `src/legacy_extractor/cli.py` (subcomando `cobertura`)
- Test: `tests/test_cobertura.py`

**Interfaces:**
- Produces (también lo usará el motor React):
  - `elementos(artefacto: Formulario | Menu) -> list[str]` — ids en mayúsculas, orden estable del modelo:
    `parametro:<P>`, `bloque:<B>`, `item:<B>.<I>`, `trigger:<ambito>.<NOMBRE>` (con sufijo `@<ejecucion>` si `ejecucion` no es nula), `unidad:<NOMBRE>`, `relacion:<R>`, `lov:<L>`, `grupo_registros:<G>`, `alerta:<A>`, `timer:<T>`, `objeto_reporte:<O>`; para menú: `item_menu:<SUBMENU>.<ITEM>`, `unidad:<NOMBRE>`. Recorre triggers de formulario, bloque e ítem.
  - `ids_trazabilidad(md: str) -> set[str]` — de cada fila de tabla markdown, el texto entre comillas invertidas de la **primera** celda, en mayúsculas; filas sin comillas invertidas en la primera celda se ignoran.
  - `comparar(esperados: list[str], declarados: set[str]) -> tuple[list[str], list[str]]` — `(faltantes, sobrantes)`, faltantes en el orden de `esperados`, sobrantes ordenados.
  - CLI: `legacy-extractor cobertura <modelo/<tipo>/<X>.json> <TRAZABILIDAD.md>` → imprime `Faltan (n):` y `Sobran (n):` con un id por línea; código 0 si ambos vacíos, 1 si no, 2 si el artefacto no es formulario ni menú (mensaje `cobertura solo admite formularios y menús, no <tipo>`).
- Carga del JSON: `ADAPTADOR_DOCUMENTO.validate_json(texto).artefacto` (`model.py`).

- [ ] **Step 1: Pruebas que fallan** en `tests/test_cobertura.py`, con `tests/golden/sinteticos/formulario/SINT_FORM.json` y `tests/golden/sinteticos/menu/*.json`:
  - `test_elementos_formulario`: contiene `trigger:SINT_FORM.WHEN-NEW-FORM-INSTANCE`, `trigger:SINIESTROS.POST-QUERY`, `bloque:SINIESTROS`, y no tiene duplicados (`len(l) == len(set(l))`).
  - `test_trigger_con_ejecucion_no_se_colapsa`: formulario construido en la prueba con dos triggers del mismo nombre y ámbito, `ejecucion` `before` y `after` → dos ids distintos `...@BEFORE`, `...@AFTER`.
  - `test_elementos_menu`: ids `item_menu:` para cada ítem del golden de menú.
  - `test_ids_trazabilidad`: tabla con filas `` | `trigger:x.pre-insert` | ... | `` , `| sin comillas | ... |` y encabezado → `{"TRIGGER:X.PRE-INSERT"}`.
  - `test_comparar`: `comparar(["A","B"], {"B","C"}) == (["A"], ["C"])`.
  - `test_cli_completo` (código 0), `test_cli_faltan_y_sobran` (código 1, salida contiene `Faltan (` y `Sobran (`), `test_cli_rechaza_libreria` (golden `libreria/SINT_LIB.json`, código 2, mensaje exacto de arriba). Usar `main([...])` y `capsys`.
- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_cobertura.py` → FAIL (`ModuleNotFoundError: legacy_extractor.cobertura`).
- [ ] **Step 3: Implementar** las funciones y el subcomando con las firmas de arriba (recorrido directo de listas del modelo; sin `hijos` genérico, para controlar el formato del id).
- [ ] **Step 4:** `.venv/bin/pytest -q tests/test_cobertura.py` → PASS; `.venv/bin/pytest -q` completo en verde.

### Task 4: Motor `apex/`, `react/`, skill y cambios de proyecto

**Files:**
- Create: `apex/README.md`, `apex/GUIA_MIGRACION_APEX.md`, `apex/referencia/equivalencias.md`, `apex/referencia/convenciones.md`, `apex/referencia/seguridad.md`, `apex/plantillas/TRAZABILIDAD.md`, `apex/plantillas/PRUEBAS.md`, `apex/plantillas/PENDIENTES.md`, `apex/plantillas/MEJORAS_SEGURIDAD.md`
- Create: `react/README.md` (reservado; remite a `../formstoreact` como ejemplo de referencia)
- Create: `.claude/skills/migrar-apex/SKILL.md`
- Modify: `.claude/settings.json` (quitar las reglas `deny` sobre `clientes/**`, decisión del usuario en el spec §2)
- Modify: `context.md` §1, §2, §4, §8 (paso 11), §9; `CLAUDE.md` (sección Arquitectura: `apex/`, `react/`, skill, `cobertura`)
- Test: `tests/test_motor_apex.py`

**Interfaces:**
- Consumes: `cobertura` (Task 3), ejemplos y comandos de Task 2.
- Produces:
  - `TRAZABILIDAD.md`: tabla `| Elemento | Qué hace | Destino APEX | Dónde | Estado |`; primera celda = id de `cobertura` entre comillas invertidas; Estado ∈ `migrado`, `pendiente`, `no migrado: <razón>`.
  - `convenciones.md`: id de aplicación por cliente (`100`), páginas por módulo en bloques de 100 (módulo 1 → 1000–1099…), alias de página `<MOD>-<FORM>`, paquete `<MOD>_<FORM>_PKG`, ítems `P<página>_<ITEM>`, esquema de análisis = dueño de las tablas.
  - Skill `migrar-apex`, argumentos `<cliente> <MÓDULO> [<FORM>]`; flujo del spec §10 (contexto → plan + trazabilidad → PL/SQL compilado con SQLcl → APEXlang `validate`/`import` → prueba en navegador contra el Forms → `cobertura` en 0 → cierre). Máximo 3 ciclos fallidos de `apex validate`/`import` por página → salida de escape C (instrucciones manuales en `PENDIENTES.md`).
  - Salida por cliente: `clientes/<c>/apex/aplicacion/` (APEXlang de la única app), `clientes/<c>/apex/<MÓDULO>/{sql/,TRAZABILIDAD.md,PRUEBAS.md,PENDIENTES.md}`, `clientes/<c>/apex/MEJORAS_SEGURIDAD.md`.

- [ ] **Step 1: Prueba que falla** `tests/test_motor_apex.py`:
  - `test_archivos_del_motor`: existen todos los archivos de **Files**.
  - `test_skill_frontmatter`: `SKILL.md` empieza con `---`, tiene `name: migrar-apex` y `description:` no vacía.
  - `test_rutas_de_la_skill_existen`: toda ruta `apex/...` citada entre comillas invertidas en `SKILL.md` y en `GUIA_MIGRACION_APEX.md` existe.
  - `test_plantilla_trazabilidad_compatible`: `ids_trazabilidad(plantilla)` devuelve el id de la fila de ejemplo (`trigger:FORM.WHEN-NEW-FORM-INSTANCE`).
- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_motor_apex.py` → FAIL.
- [ ] **Step 3: Escribir** `equivalencias.md` (tabla del spec §7 + ejemplo APEXlang de `apex/referencia/` por fila; lo no confirmado con `SUPUESTO:`), `convenciones.md`, `seguridad.md` (cuentas de BD hoy; base de la mejora), plantillas, `GUIA_MIGRACION_APEX.md` (paso a paso para personas: preparar cliente — convertir en su servidor, traer XML/`.lxbd.json`/DDL+código bajo NDA, cargar esquema en `lx-oracle` —, analizar, migrar por formulario, probar, validar en la BD del cliente, entregar), `apex/README.md`, `react/README.md`, `SKILL.md` (principios de Global Constraints, flujo, límites, qué leer de `apex/`).
- [ ] **Step 4: Cambios de proyecto**: `.claude/settings.json`, `context.md` §1/§2/§4/§8/§9, `CLAUDE.md`.
- [ ] **Step 5:** `.venv/bin/pytest -q` → todo en verde.

### Task 5: Piloto CATEGORIAS (ciclo completo con un formulario simple)

**Files:**
- Create: `clientes/formstoreact/apex/aplicacion/` (app 100), `clientes/formstoreact/apex/<MÓDULO de CATEGORIAS>/{sql/,TRAZABILIDAD.md,PRUEBAS.md,PENDIENTES.md}` (el módulo sale de `informes/`)
- Modify: `apex/referencia/equivalencias.md`, `apex/GUIA_MIGRACION_APEX.md`, `.claude/skills/migrar-apex/SKILL.md` (lo aprendido)

**Interfaces:**
- Consumes: skill (Task 4), `cobertura` (Task 3), entorno (Task 1), salida del extractor de formstoreact.

- [ ] **Step 1:** Regenerar la salida del extractor de formstoreact (`legacy-extractor todo`) y confirmar que existe `modelo/formulario/CATEGORIES_FORM.json` (nombre real según el índice).
- [ ] **Step 2:** Ejecutar `/migrar-apex formstoreact <MÓDULO> CATEGORIES_FORM`.
- [ ] **Step 3: Verificar**: `legacy-extractor cobertura <modelo>/formulario/<FORM>.json <...>/TRAZABILIDAD.md` → código 0; `apex validate` sin errores; app importada; en el navegador: consultar, insertar, modificar y borrar una categoría y comparar con el mismo formulario en el Forms de la VM (el usuario confirma); resultado escrito en `PRUEBAS.md`.
- [ ] **Step 4:** Volcar lo aprendido en equivalencias, guía y skill; `.venv/bin/pytest -q` en verde.

### Task 6: Piloto ORDERS (maestro-detalle con escenarios de formstoreact)

**Files:**
- Create: `apex/referencia/escenarios_orders.md` (copia adaptada de los casos de `../formstoreact/pipeline/stage4_validate` y `stage5_shadow/RESULTADOS_SOMBRA_ORDERS.md`, con atribución MIT-0)
- Create: `clientes/formstoreact/apex/<MÓDULO de ORDERS>/...`

**Interfaces:**
- Consumes: Task 5. Resultado esperado de la clasificación: los 22 triggers de `../formstoreact/docs/REGLAS_DE_NEGOCIO.md`, con "API" sustituido por proceso/validación APEX o paquete.

- [ ] **Step 1:** Copiar los escenarios (precios de los 11 productos, totales de las órdenes 1–8, guardas ORA-20001..20004, ciclo Confirmed → Ready → Paid con fila de pago, `ORDER_SEQ`/`ITEM_SEQ`, borrado del maestro con detalles bloqueado con el mensaje exacto `Cannot delete master record when matching detail records exist.`).
- [ ] **Step 2:** `/migrar-apex formstoreact <MÓDULO> ORDERS`.
- [ ] **Step 3: Verificar**: `cobertura` → 0; trazabilidad coherente con los 22 triggers de formstoreact (diferencias explicadas); cada escenario ejecutado en la página APEX (navegador) y comparado con el resultado del PL/SQL directo y del Forms; tabla de resultados en `PRUEBAS.md` sin ocultar diferencias.
- [ ] **Step 4:** Volcar lo aprendido; `.venv/bin/pytest -q` en verde.

### Task 7: Menú MAIN_MENU, autenticación y mejoras de seguridad

**Files:**
- Modify: `clientes/formstoreact/apex/aplicacion/` (navegación, autenticación "Database Accounts", autorización)
- Create: `clientes/formstoreact/apex/MEJORAS_SEGURIDAD.md`, trazabilidad del menú

- [ ] **Step 1:** `/migrar-apex formstoreact <MÓDULO> MAIN_MENU` (formulario-menú de la cafetería: botones → entradas de navegación).
- [ ] **Step 2: Verificar**: `cobertura` → 0; entrar con un usuario de BD; cada entrada abre su página; usuario sin el rol no ve lo protegido (si el ejemplo no tiene roles, se prueba con uno creado para la prueba y se anota).
- [ ] **Step 3:** `MEJORAS_SEGURIDAD.md` (recomendación para APEX y para React) desde la plantilla.

### Task 8: Cierre del paso 11

**Files:**
- Modify: `context.md` §6 (decisiones), §8 (paso 11 ✔), §9; `docs/LIMITACIONES.md` (Reports sin migrar, límites del motor)

- [ ] **Step 1:** `.venv/bin/pytest -q` → todo en verde; anotar el número en §9.
- [ ] **Step 2:** `legacy-extractor comparar` entre dos ejecuciones de formstoreact → sin diferencias (el extractor no cambió su salida).
- [ ] **Step 3:** Resumen al usuario (qué funcionó, qué quedó en `PENDIENTES.md`, supuestos abiertos) y **detenerse a esperar aprobación**.
