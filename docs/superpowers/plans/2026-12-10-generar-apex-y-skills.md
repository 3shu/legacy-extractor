# `generar --destino apex` y skills sobre lo generado — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** que las skills `migrar-react` y `migrar-apex` trabajen solo sobre `TAREAS_IA.json`, y que `generar` tenga un
segundo destino, APEX 26.2 en APEXlang, con el código manual en `<MOD>_<FORM>_MANUAL_PKG`.

**Architecture:** lo común a los dos emisores (lectura de planes, tareas, trazabilidad y manifiesto) pasa a
`generacion/comun.py`. `generacion/emisores/apex.py` + `generacion/plantillas/apex/*.apx.j2` generan una página de
listado y una modal por pantalla del plan, el menú, las LOV compartidas, la trazabilidad y las tareas. Lo que el
emisor APEX no cubre se pasa a `pendiente_ia`.

**Tech Stack:** Python 3.13, jinja2 (StrictUndefined), pytest, SQLcl 26.3.2 (`apex validate` / `apex import`).

**Spec:** `docs/superpowers/specs/2026-12-10-generar-apex-y-skills-design.md`

## Global Constraints

- Determinista, sin red, sin IA y sin marcas de tiempo: dos ejecuciones con el mismo `plan/` dan los mismos bytes.
- Textos, comentarios y mensajes en español; lo no verificado lleva `SUPUESTO:`.
- Sin dependencias nuevas.
- `generar` nunca sobrescribe `<MÓDULO>/sql/<mod>_<form>_manual_pkg.sql`, `<MÓDULO>/TRAZABILIDAD_<FORM>.md` ni las
  páginas `<base>+50..99`.
- Ningún id de `cobertura` se omite: `cobertura` en 0/0 sobre `generado/TRAZABILIDAD_<FORM>.md`.
- APEXlang: cada construcción se copia de `clientes/formstoreact/apex/aplicacion/pages/p0100*.apx` o de
  `apex/referencia/apexlang/lx-referencia/`; las propiedades dudosas se comprueban en `apexlang_meta_data.json`
  (dentro de `/Users/3shumac/Documents/apps/oracle/sqlcl/lib/ext/apexlang-compiler.jar`, ver
  `apex/referencia/LEEME.md`).
- Páginas: base del módulo = `1000 + 100 × i`, con `i` = posición del módulo en el orden alfabético de los módulos de
  `<salida>/plan/`. Generadas desde `base+0` (listado `base+2k`, modal `base+2k+1` para la pantalla k); manuales
  `base+50..99`. Alias `<MOD>-<FORM>` y `<MOD>-<FORM>-<BLOQUE>` (en mayúsculas, con guiones); ítems
  `P<página>_<ITEM>`; `executionMappingIdentifier` / `savedReportMappingIdentifier` = `<página><nn>`.
- Contrato del paquete manual, exacto:
  `procedure al_cargar(p_bloque varchar2)`, `function validar(p_bloque varchar2) return varchar2`,
  `procedure antes_de_guardar(p_bloque varchar2, p_operacion varchar2)`,
  `procedure despues_de_guardar(p_bloque varchar2, p_operacion varchar2)` (`p_operacion` ∈ `INSERT`, `UPDATE`,
  `DELETE`).
- Se ejecuta `.venv/bin/pytest -q` completo antes de cada commit. Commits en la rama `paso-12c` solo con la
  aprobación de Mario (CLAUDE.md: «Commit o push solo cuando el usuario lo pida»): los pasos «Commit» de este plan
  quedan como «preparar el commit y pedir aprobación».

## Review Focus

1. **Módulo con un solo formulario generado (`generar … SINT_GEN`) después de generar el módulo entero:** se
   esperan los mismos bytes y que no se borren las páginas de los otros formularios. Prueba en Task 3
   (`test_apex_idempotente_y_manual_intocable`).
2. **El plan deja de tener una pantalla** (página huérfana): se espera que se borre su `.apx`. Prueba en Task 3.
3. **Nombres de bloque o ítem con `$`, `#` o minúsculas** en alias, ítems y nombres de componente: se esperan
   identificadores APEXlang válidos (`[A-Z0-9_-]`). Prueba en Task 3 (`test_identificadores_apex`).
4. **Módulos de sobra para que la página base pase de 9900** (más de 90 módulos): se espera `ErrorGenerar`, no
   páginas que choquen con la 9999 de login. Prueba en Task 3.
5. **Que la persona edite un `.apx` generado a mano:** se pierde al regenerar. La cabecera `comments` de cada página
   dice «NO EDITAR: se reescribe; lo manual va en <paquete> o en páginas <base>+50..99». Prueba en Task 3.

---

### Task 1: Skill `migrar-react` y guía sobre lo generado

**Files:**
- Modify: `.claude/skills/migrar-react/SKILL.md` (sección «Flujo por formulario»)
- Modify: `react/GUIA_MIGRACION_REACT.md`
- Test: `tests/test_motor_react.py`

**Interfaces:**
- Consumes: CLI existente `planificar`, `generar --destino react`, `cobertura`.
- Produces: el ciclo documentado que la skill APEX copia en Task 5.

- [ ] **Step 1: Prueba que falla** en `tests/test_motor_react.py`:

```python
def test_skill_parte_de_lo_generado():
    s = SKILL.read_text(encoding="utf-8")
    for x in ("legacy-extractor planificar", "--destino react", "TAREAS_IA.json",
              "generado/TRAZABILIDAD_", "0 tareas", "nunca se edita"):
        assert x in s, x
```

- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_motor_react.py::test_skill_parte_de_lo_generado` → FAIL.
- [ ] **Step 3:** reescribir el flujo según el spec §5.1: los pasos 1 a 4, la regla «nada dentro de `generado/` se
  edita a mano (nunca se edita)», los patrones que faltan van a `PATRONES_NUEVOS.md` y los pasos existentes de
  sombra, navegador y cierre quedan después. La guía recibe el mismo ciclo con los comandos completos (ejemplo de La
  Regional de `docs/guia-levantar-local.md` §3).
- [ ] **Step 4:** pytest de la prueba → PASS. Verificación real: `generar clientes/La_Regional/salida FIANZAS
  --destino react --cliente clientes/La_Regional/config --destino-dir clientes/La_Regional/react` termina con
  `tareas: 0`, y `cobertura` da 0/0 para los cuatro formularios con `FIANZAS/generado/TRAZABILIDAD_<FORM>.md`.
- [ ] **Step 5:** preparar el commit (`docs: migrar-react parte de planificar + generar`) y pedir aprobación.

### Task 2: `generacion/comun.py` (sin cambiar la salida de React)

**Files:**
- Create: `src/legacy_extractor/generacion/comun.py`
- Modify: `src/legacy_extractor/generacion/emisores/react.py`
- Test: `tests/test_generar.py`

**Interfaces:**
- Produces (en `comun.py`):
  - `class ErrorGenerar(Exception)` (react.py la reexporta)
  - `seg(nombre: str) -> str`, `ident(nombre: str) -> str`, `md(s: str) -> str`, `efectivo(c: dict) -> dict`
  - `cargar_planes(salida: Path, objetivo: str) -> tuple[str, list[dict]]`: módulo y planes; los mismos errores que
    hoy.
  - `filas_manual(ruta: Path) -> dict[str, str]`
  - `tareas(plan: dict, f: Formulario, por_padre: dict, resueltas: dict, destino: dict) -> list[dict]`: `destino`
    va tal cual en cada tarea.
  - `trazabilidad(plan: dict, modulo: str, destino_nombre: str, resueltas: dict, ruta_generado: Callable[[str], str],
    ruta_manual: str) -> str`: `destino_nombre` es «React + NestJS» o «APEX 26.2»; `ruta_generado(tipo)` da la ruta
    del archivo generado para el tipo de id.
  - `conteo(plan: dict, resueltas: dict) -> dict`: `elementos` y `pct_generado` del manifiesto.
  - `elemento_modelo`, `tablas` (se mueven sin cambios).
- [ ] **Step 1: Prueba que falla**: `test_react_bytes_sin_cambio` genera el fixture y compara `_arbol(destino)` con
  la golden `tests/golden/generar_react/` (se crea **antes** de mover código, con `LX_ACTUALIZAR_GOLDEN=1`, desde la
  rama actual).
- [ ] **Step 2:** crear la golden con el código actual y comprobar que la prueba pasa; luego mover las funciones.
- [ ] **Step 3:** `react.py` usa `comun.py`; ningún nombre privado viejo (`_seg`, `_tareas`, etc.) queda duplicado.
- [ ] **Step 4:** `.venv/bin/pytest -q tests/test_generar.py tests/test_planificar.py` → PASS, con la golden sin
  diferencias.
- [ ] **Step 5:** preparar el commit (`refactor: lo común de generar a comun.py`).

### Task 3: Emisor APEX

**Files:**
- Create: `src/legacy_extractor/generacion/emisores/apex.py`
- Create: `src/legacy_extractor/generacion/plantillas/apex/listado.apx.j2`, `modal.apx.j2`,
  `navigation-menu.apx.j2`, `lov.apx.j2`, `manual_pkg.sql.j2`
- Modify: `src/legacy_extractor/cli.py` (`--destino` con `choices=["react", "apex"]` y despacho al emisor)
- Test: `tests/test_generar_apex.py` (fixture `tests/fixtures/generacion/` vía `test_planificar.preparar`)

**Interfaces:**
- Consumes: `comun.py` (Task 2).
- Produces: `generar(salida: Path, objetivo: str, destino: Path) -> dict` en `emisores/apex.py`, con la misma forma
  de retorno que React (`modulo`, `destino: "apex"`, `formularios`, `avisos`, `manual_creados`, `tareas`).
  Escribe:
  - `destino/aplicacion/pages/p<NNNNN>-<alias en minúsculas>.apx`
  - `destino/aplicacion/shared-components/lists/navigation-menu.apx` (Home en la secuencia 10 + un `entry` por
    formulario generado de todos los `*/generado/manifiesto_generado.json` + `menu_extra` de
    `clientes/<c>/config/generacion.yaml` si se pasa `--cliente`)
  - `destino/aplicacion/shared-components/lovs/<lov en minúsculas>.apx` (LOV sin binds)
  - `destino/<MÓDULO>/generado/{TRAZABILIDAD_<FORM>.md, TAREAS_IA.json, manifiesto_generado.json}`
  - una sola vez: `destino/<MÓDULO>/sql/<mod>_<form>_manual_pkg.sql` (spec + body de los 4 ganchos vacíos, `null;`)

**Reglas que el emisor fija:**
- Lo que pasa a `pendiente_ia` con la razón `sin generador en destino apex: <destino del plan>`: los elementos
  `generado` cuyo `patron` empieza por `lookup_descripcion`; los de destino «campo calculado por lookup»,
  «parámetro de la pantalla» o «parámetros de la pantalla»; los `LOV:`/`GRUPO_REGISTROS:` de una LOV con `binds`
  no vacíos.
- Clave del registro: ROWID (`SUPUESTO:` hasta Task 4); si Task 4 muestra que APEXlang no lo acepta, se usan las
  columnas `nulo: false` de la clave primaria de la instantánea, y sin ella la pantalla pasa a pendiente_ia.
- Modal: procesos en este orden, cada uno con su `executionMappingIdentifier`: `formInitialization` →
  `<pkg>.al_cargar('<BLOQUE>')` (beforeHeader); validación `functionBody` → `return <pkg>.validar('<BLOQUE>');`;
  `<pkg>.antes_de_guardar('<BLOQUE>', :REQUEST)`, `formAutoRowProcessing`,
  `<pkg>.despues_de_guardar('<BLOQUE>', :REQUEST)` y `closeDialog`. Los botones de la modal tienen
  `buttonName` `INSERT`/`UPDATE`/`DELETE` (= `p_operacion`) según `operaciones`.
- Detalle: región `interactiveReport` en la modal del maestro con `where` = los filtros `fuente: bloque` del plan
  sobre los ítems de la modal del maestro, y enlace a la modal del detalle.
- [ ] **Step 1: Pruebas que fallan** (`tests/test_generar_apex.py`):
  - `test_generar_apex`: con el fixture, existen `p01000-mod-sint-gen-sint-gen-b01.apx` y la modal `p01001`; el
    listado contiene `tableName: POLIZAS` (o el de la pantalla del fixture) y `pagination {` con
    `rowRangesXToYOfZ`; la modal llama a los 4 ganchos del paquete `mod_sint_gen_sint_gen_manual_pkg`;
    `TAREAS_IA.json` incluye `TRIGGER:B02.POST-QUERY` con la razón `sin generador en destino apex`; `cobertura` da 0
    con `generado/TRAZABILIDAD_SINT_GEN.md`.
  - `test_apex_idempotente_y_manual_intocable`: dos ejecuciones con los mismos bytes; generar el formulario solo
    deja el mismo árbol; el paquete manual editado y una página `p01050-*.apx` no se tocan; una página huérfana
    listada en el manifiesto anterior se borra.
  - `test_identificadores_apex`: todo `alias:` y todo `pageItem P…` cumplen `^[A-Z0-9_-]+$`, y los
    `executionMappingIdentifier` son únicos en la aplicación.
  - `test_pagina_base_desborda`: 91 módulos en `plan/` → `ErrorGenerar`.
  - `test_cabecera_no_editar`: cada página generada contiene `NO EDITAR`.
  - `test_sin_app`: sin `aplicacion/application.apx` → `ErrorGenerar` que menciona `apex/plantillas/aplicacion/`.
- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_generar_apex.py` → FAIL.
- [ ] **Step 3:** implementar el emisor y las plantillas.
- [ ] **Step 4:** `.venv/bin/pytest -q` completo → PASS.
- [ ] **Step 5:** preparar el commit (`feat: generar --destino apex`).

### Task 4: Validar en APEX real y piloto formstoreact

**Files:**
- Modify: `tests/test_generar_apex.py` (`test_apex_validate`)
- Modify: plantillas de `plantillas/apex/` según lo que diga `apex validate`

- [ ] **Step 1:** `test_apex_validate`: copia `apex/plantillas/aplicacion/` a tmp, ejecuta `generar` y corre
  `$LX_SQLCL -S /nolog` con `apex validate -input aplicacion`. Pasa si la salida no trae errores; `pytest.skip`
  si `LX_SQLCL` (por defecto `/Users/3shumac/Documents/apps/oracle/sqlcl/bin/sql`) no existe.
  *SUPUESTO:* `apex validate` funciona sin conexión; si exige conexión, la prueba usa `APP_DATA` de `.env` y se
  omite si `lx-oracle` no está levantada.
- [ ] **Step 2:** corregir las plantillas hasta que `apex validate` pase. Queda decidido el tema ROWID frente a la
  clave primaria (anotar el resultado en `apex/referencia/LEEME.md` «Cosas que se aprendieron»).
- [ ] **Step 3:** piloto: respaldar `clientes/formstoreact/apex/` en `clientes/formstoreact/apex_a_mano/`, ejecutar
  `clasificar`, `planificar` y luego `generar MOD_CATEGORIES_FORM` y `generar MOD_CUSTOMERS_FORM` con
  `--destino apex --destino-dir clientes/formstoreact/apex`, borrar las páginas hechas a mano
  `p01000/p01001/p01100/p01101` antes de generar y ejecutar `scripts/apex.sh subir formstoreact`.
  Resultado esperado: importación sin errores y URL impresa.
- [ ] **Step 4:** en el navegador (Claude in Chrome), listado y modal de Categories y de Customers: consultar,
  alta, cambio y borrado con ids desechables, y con aprobación de Mario para escribir en `lx-oracle`. Comparar con
  `apex_a_mano/`.
- [ ] **Step 5:** preparar el commit (`test: apex validate del emisor; piloto formstoreact`).

### Task 5: Skill `migrar-apex`, documentación y cierre del paso

**Files:**
- Modify: `.claude/skills/migrar-apex/SKILL.md`, `apex/GUIA_MIGRACION_APEX.md`, `apex/referencia/convenciones.md`
  (base de página alfabética, `base+50..99` manuales, paquete manual)
- Modify: `docs/flujo-migracion.md`, `context.md` §6, §8 y §9, `CLAUDE.md` (pieza `emisores/apex.py`)
- Test: `tests/test_motor_apex.py`

- [ ] **Step 1:** prueba que falla, `test_skill_apex_parte_de_lo_generado` (igual que en Task 1, con
  `--destino apex`, `manual_pkg`, `TAREAS_IA.json`, `scripts/apex.sh subir`).
- [ ] **Step 2:** FAIL → reescribir el flujo según el spec §5.4 → PASS.
- [ ] **Step 3:** `.venv/bin/pytest -q` completo en verde; `docs/flujo-migracion.md` sin la marca «no existe» en
  4A y sin el hueco de React.
- [ ] **Step 4:** detenerse y pedir a Mario la aprobación del paso (CLAUDE.md).
