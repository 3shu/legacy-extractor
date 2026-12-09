# Migración Forms → React + NestJS (paso 12) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Motor de migración a React + NestJS (`react/` + skill `migrar-react` + modo sombra compartido) que sirve para cualquier cliente, probado con el piloto formstoreact (CATEGORIAS, ORDERS, MAIN_MENU).

**Architecture:** El extractor no cambia. `react/referencia/` es la app ORDERS de formstoreact (copiada, apuntando a `lx-oracle`, con login por cuentas de BD); `react/plantillas/aplicacion/` es el esqueleto vacío del que nace la app de cada cliente; `sombra/lx_sombra.py` (raíz) es la biblioteca del modo sombra, compartida con APEX. La skill escribe en `clientes/<c>/react/`.

**Tech Stack:** NestJS 12 + node-oracledb 26 (thin), React 19 + Vite 8 + TanStack + shadcn-admin, Jest, Vitest (versiones del `package-lock.json` de formstoreact); Node 24.13 / npm 11.16 (ya instalados); Python 3.13 + oracledb + pytest (ya aprobados).

**Spec:** `docs/superpowers/specs/2026-12-06-migracion-react-design.md`

## Global Constraints

- **`npm install` descarga paquetes: pedir aprobación al usuario antes de la primera ejecución** (una vez para referencia + plantilla). Sin dependencias npm ni Python nuevas sin aprobación; las versiones salen del `package-lock.json` de formstoreact.
- `../formstoreact` es de solo lectura: se copia, no se modifica.
- Pila fija para todos los clientes: la de formstoreact. Sin pasos de adaptación de pila.
- La BD es la fuente de verdad (paquetes y triggers de BD se invocan, no se reescriben); fase 1 = replicar, no mejorar; cada regla reimplementada lleva `// Origen: <trigger o unidad>`.
- SQL de la API **sin calificar** (`ORDERS`, `pkg_orders`), resuelto por sinónimos, como Forms.
- Modo sombra obligatorio si el formulario invoca PL/SQL o reimplementa reglas; migrado = 0 diferencias + `PRUEBAS.md` en el navegador. Camino legado: solo lo que vive en la BD y el código del `.fmb` con el único cambio `:BLOQUE.ITEM` → bind; lo que use built-ins de Forms → `sombra: no cubre (built-in <X>)`.
- Credenciales solo en `.env` (documentadas en `.env.example`): `LX_REACT_DB_DSN` (def. `localhost:1522/FREEPDB1`), `LX_REACT_API_PORT` (3100), `LX_REACT_WEB_PORT` (5273), `VITE_API_URL`, `LX_SOMBRA_DSN`, `LX_SOMBRA_API`, `LX_SOMBRA_USUARIO`, `LX_SOMBRA_CONTRASENA`, `LX_PRUEBA_VENDEDOR_PASSWORD`, `LX_PRUEBA_CONSULTA_PASSWORD`. (La spec decía `LX_REACT_SOMBRA_*`; se renombra a `LX_SOMBRA_*` porque la biblioteca es compartida.)
- Credenciales de usuario solo en memoria del servidor; cookie `httpOnly`, `SameSite=Strict`.
- Nada de la cafetería en `react/plantillas/` ni en la skill (lo vigila una prueba).
- `node_modules/`, `dist/`, `.tanstack/` fuera de git.
- Documentación, mensajes y comentarios en español.
- El proyecto no es un repositorio git: no hay pasos de commit.
- Al cerrar el paso: `.venv/bin/pytest -q` en verde, `context.md` §8/§9 y `CLAUDE.md` actualizados; detenerse y esperar aprobación.

## Review Focus

1. Contraseña incorrecta o cuenta bloqueada (ORA-01017, ORA-28000) → 401 con mensaje claro, no 500. Prueba en Task 4.
2. Cookie de una sesión que ya no existe (API reiniciada, sesión caducada) → 401 y la web vuelve a `/login`, no una pantalla rota. Pruebas en Task 4.
3. Los usuarios y grants nuevos cambian lo que `db-extraer` ve de APP_DATA → `test_bd_viva_coincide_con_fixtures` debe seguir en verde; si no, detenerse y preguntar (no regenerar fixtures por cuenta propia). Paso en Task 2.
4. `:BLOQUE.ITEM` dentro de una cadena o comentario no se reemplaza; `:GLOBAL.*`, `:SYSTEM.*`, `:PARAMETER.*` no se convierten en binds sino en "no cubre". Pruebas en Task 1.
5. API caída o legado con error inesperado durante la sombra → el caso cuenta como diferencia y el código de salida es ≠ 0; nunca "0 diferencias" por no haber comparado. Prueba en Task 1.

---

### Task 1: Biblioteca compartida del modo sombra

**Files:**
- Create: `sombra/__init__.py` (vacío), `sombra/lx_sombra.py`
- Modify: `pyproject.toml` (`[tool.pytest.ini_options] pythonpath = ["."]`)
- Test: `tests/test_sombra.py`

**Interfaces:**
- Produces (en `sombra.lx_sombra`):
  - `class NoCubre(Exception)` — `.motivo: str` (p. ej. `"built-in MESSAGE"`, `"variable :SYSTEM.CURSOR_RECORD"`).
  - `bind_items(codigo: str) -> tuple[str, list[str]]` — reemplaza `:BLOQUE.ITEM` por `:BLOQUE__ITEM` y devuelve los nombres de bind en orden de aparición, sin duplicados. Recorre tokens de `legacy_extractor.plsql.lexer.tokenizar` (no toca cadenas ni comentarios). Lanza `NoCubre` si aparece `:GLOBAL.`, `:SYSTEM.` o `:PARAMETER.`, o si `legacy_extractor.plsql.analyzer.buscar_builtin` reconoce como built-in de Forms algún identificador llamado en el código.
  - `iguales_dinero(a, b, tol: float = 0.005) -> bool`
  - `@dataclass Resultado(caso: str, legado: str, moderno: str, coincide: bool)`
  - `class Sombra(nombre: str, salida: Path)`: `plsql(bloque: str, binds: dict) -> dict` (ejecuta con python-oracledb como `LX_SOMBRA_USUARIO` en `LX_SOMBRA_DSN`; los binds con valor `oracledb.NUMBER`/`STRING` como tipo se crean como OUT y se devuelven), `codigo_error(bloque: str, binds: dict) -> int | None` (número ORA o `None` si no falla), `consulta(sql: str, binds: dict) -> list[dict]`, `api(metodo: str, ruta: str, cuerpo: dict | None = None) -> tuple[int, object]` (contra `LX_SOMBRA_API`; la primera llamada hace `POST /api/auth/login` con las credenciales de sombra y reutiliza la cookie), `comparar(caso: str, legado, moderno, igual=operator.eq) -> bool`, `caso(nombre)` (decorador: si la función lanza, registra `Resultado(coincide=False)` con el error en `moderno`; si lanza `NoCubre`, lo registra aparte como "no cubre"), `informe() -> int` (escribe `salida/RESULTADOS_SOMBRA_<NOMBRE>.md` con tabla caso/legado/moderno/igual + lista "no cubre", imprime resumen, devuelve nº de diferencias). Carga `.env` de la raíz sin pisar variables ya definidas.

- [ ] **Step 1: Pruebas que fallan** en `tests/test_sombra.py` (sin BD; la API se simula con `http.server` en un hilo):
  - `test_bind_items_reemplaza`: `bind_items("SELECT x INTO :ORDERS.TOTAL FROM t WHERE id = :ORDERS.ORDER_ID AND y = :ORDERS.TOTAL")` → `("SELECT x INTO :ORDERS__TOTAL FROM t WHERE id = :ORDERS__ORDER_ID AND y = :ORDERS__TOTAL", ["ORDERS__TOTAL", "ORDERS__ORDER_ID"])`.
  - `test_bind_items_respeta_cadenas_y_comentarios`: `"v := ':A.B'; -- :C.D\n x := :E.F;"` → solo cambia `:E.F`; binds `["E__F"]`.
  - `test_bind_items_globales_no_cubre` (parametrizada con `:GLOBAL.USUARIO`, `:SYSTEM.CURSOR_RECORD`, `:PARAMETER.P1`) → `pytest.raises(NoCubre)`.
  - `test_bind_items_builtin_no_cubre`: `"MESSAGE('x'); RAISE FORM_TRIGGER_FAILURE;"` → `NoCubre` con `"MESSAGE"` en `.motivo`.
  - `test_iguales_dinero`: `(1.004, 1.0)` → True; `(1.006, 1.0)` → False; `(None, 1)` → False.
  - `test_api_caida_cuenta_como_diferencia`: `LX_SOMBRA_API` a un puerto sin servidor; un caso que llama `s.api(...)` → `s.informe() == 1` y el informe contiene `DIFF`.
  - `test_api_inicia_sesion_y_reusa_cookie`: servidor falso que responde `Set-Cookie: lx_sesion=abc` en `/api/auth/login` y exige esa cookie en `/api/x` → dos llamadas a `s.api("GET", "/api/x")` devuelven 200 y el login se hizo una sola vez.
  - `test_no_cubre_no_es_diferencia`: un caso que lanza `NoCubre("built-in GO_BLOCK")` → `informe() == 0` y el archivo lista `built-in GO_BLOCK` en "no cubre".
- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_sombra.py` → FAIL (`ModuleNotFoundError: sombra`).
- [ ] **Step 3:** Implementar `sombra/lx_sombra.py` y `pythonpath` en `pyproject.toml`. Solo stdlib + oracledb + `legacy_extractor`.
- [ ] **Step 4:** `.venv/bin/pytest -q tests/test_sombra.py` → PASS; `.venv/bin/pytest -q` → todo en verde.

### Task 2: Usuarios de prueba en `lx-oracle`

**Files:**
- Create: `docker/sql/usuarios_prueba.sql` (idempotente; contraseñas por variables de sustitución, nunca en el archivo)
- Create: `docker/usuarios_prueba.sh` (lee `.env`, ejecuta el SQL con `sqlplus / as sysdba` dentro de `lx-oracle`, contraseñas por stdin)
- Modify: `docker/initdb/01_lx.sh` (llama al mismo SQL para que una BD recreada los tenga), `docker/compose.yaml` (pasa las dos variables al contenedor si `01_lx.sh` las necesita), `.env.example`

**Interfaces:**
- Produces: en FREEPDB1, usuarios `LX_VENDEDOR` (rol `LX_VENTAS`) y `LX_CONSULTA` (sin el rol), ambos con `CREATE SESSION`, `SELECT/INSERT/UPDATE/DELETE` sobre las tablas de APP_DATA, `SELECT` sobre sus secuencias, `EXECUTE` sobre sus paquetes/funciones/procedimientos, y un sinónimo privado por objeto (mismo nombre). Generado con un bloque PL/SQL que recorre `DBA_OBJECTS` de APP_DATA (así sirve aunque cambien los objetos).

- [ ] **Step 1:** Escribir el SQL y el script. `CREATE USER` solo si no existe; grants y sinónimos con `CREATE OR REPLACE SYNONYM`.
- [ ] **Step 2:** Ejecutar `docker/usuarios_prueba.sh` dos veces → sin `ORA-` ni `SP2-` en ninguna.
- [ ] **Step 3: Verificar** con python-oracledb como `LX_VENDEDOR`: `SELECT USER FROM dual` → `LX_VENDEDOR`; `SELECT COUNT(*) FROM orders` > 0; `SELECT role FROM session_roles` contiene `LX_VENTAS`. Como `LX_CONSULTA`: misma consulta funciona y `session_roles` no contiene `LX_VENTAS`.
- [ ] **Step 4: Sin regresiones:** `.venv/bin/pytest -q` (incluida `test_bd_viva_coincide_con_fixtures`) en verde. Si esa prueba falla por los grants/sinónimos nuevos → **detenerse y preguntar**.

### Task 3: Referencia copiada y en verde contra `lx-oracle`

**Files:**
- Create: `react/referencia/api/`, `react/referencia/web/` (copia de `../formstoreact/api` y `../formstoreact/web` sin `node_modules/`, `dist/`, `.tanstack/`, `coverage/`)
- Create: `react/ATRIBUCION.md` (secciones de aws-samples MIT-0 y shadcn-admin MIT de `../formstoreact/ATRIBUCION.md`, más lo copiado en este paso), `react/LICENSE-MIT-0`
- Modify: `.gitignore` (`node_modules/`, `dist/`, `.tanstack/`, `coverage/`), `.env.example` (variables `LX_REACT_*`)

**Interfaces:**
- Produces: `react/referencia/api` arranca en `LX_REACT_API_PORT` con `npm start` leyendo el `.env` de la raíz del proyecto (`--env-file-if-exists=../../../.env`); `react/referencia/web` en `LX_REACT_WEB_PORT` (`envDir` a la raíz). `OracleService` lee `LX_REACT_DB_DSN` en lugar de `ORACLE_HOST/PORT/SERVICE`.

- [ ] **Step 1:** Copiar. **Pedir aprobación de `npm install`** (referencia y, en Task 6, plantilla) mostrando qué se descarga (las dependencias de los dos `package.json`, versiones fijadas por los `package-lock.json`).
- [ ] **Step 2:** Ajustar variables de entorno, rutas de `.env`, puertos y CORS (origen `http://localhost:${LX_REACT_WEB_PORT}`) sin tocar la lógica de ORDERS. Temporalmente la API usa `LX_SOMBRA_USUARIO/_CONTRASENA` como cuenta única (la reemplaza Task 4).
- [ ] **Step 3:** `npm install && npm run build && npm test` en `api/` → 30/30 Jest; en `web/` → build sin errores y 4/4 Vitest.
- [ ] **Step 4:** Con la API levantada como `LX_VENDEDOR`: `curl localhost:3100/health` → `{"status":"healthy","oracle":true}`; `curl localhost:3100/api/orders` → lista no vacía (prueba que los sinónimos bastan).

### Task 4: Autenticación con cuentas de BD (referencia)

**Files:**
- Create: `react/referencia/api/src/auth/{sesiones.service.ts,auth.controller.ts,sesion.guard.ts,roles.decorator.ts,auth.spec.ts}`
- Modify: `react/referencia/api/src/oracle.service.ts`, `main.ts`, `orders/*.service.ts` (reciben la sesión)
- Create: `react/referencia/web/src/routes/login.tsx`, `src/features/auth/`
- Modify: `react/referencia/web/src/lib/api.ts` (+ `api.test.ts`), `src/routes/_app/route.tsx`

**Interfaces:**
- Produces (API):
  - `POST /api/auth/login {usuario: string, contrasena: string}` → 200 `{usuario, roles: string[]}` + `Set-Cookie: lx_sesion=<id opaco aleatorio>; HttpOnly; SameSite=Strict; Path=/`; ORA-01017/ORA-28000 → 401 `{message: "Usuario o contraseña incorrectos"}` / `{message: "Cuenta bloqueada"}`.
  - `POST /api/auth/logout` → 204 y borra la sesión. `GET /api/auth/yo` → 200 `{usuario, roles}` o 401.
  - `SesionesService`: `crear(usuario, contrasena, roles): string`, `obtener(id): Sesion | undefined` (renueva `ultimoUso`; caduca tras `LX_REACT_SESION_MINUTOS`, por defecto 30), `cerrar(id)`. Solo en memoria.
  - `OracleService.run<T>(s: Sesion, fn: (c: Connection) => Promise<T>): Promise<T>` — conexión **como el usuario de la sesión**. Primero pool heterogéneo (`homogeneous: false`); si node-oracledb thin lo rechaza, `oracledb.getConnection` por llamada. La elección y el motivo se anotan en `react/referencia/LEEME.md` (Task 7).
  - `SesionGuard` global (excepto `auth/login` y `health`) → 401 sin cookie válida; `@Roles('LX_VENTAS')` → 403 si el rol no está en `sesion.roles` (roles leídos de `SESSION_ROLES` al iniciar sesión). Cookie leída del encabezado a mano (sin `cookie-parser`).
- Produces (web): `fetch` con `credentials: 'include'`; un 401 en `api.ts` lanza `SesionExpirada` y el layout `_app` redirige a `/login`.

- [ ] **Step 1: Pruebas que fallan** (`auth.spec.ts`, Jest con `OracleService` simulado):
  - `login correcto crea sesión y cookie HttpOnly SameSite=Strict`
  - `ORA-01017 → 401 "Usuario o contraseña incorrectos"`; `ORA-28000 → 401 "Cuenta bloqueada"`
  - `cookie desconocida → 401`; `sesión inactiva más de LX_REACT_SESION_MINUTOS → 401`
  - `ruta con @Roles('LX_VENTAS') y usuario sin el rol → 403`
  - `api.test.ts` (Vitest): `respuesta 401 → lanza SesionExpirada`
- [ ] **Step 2:** `npm test` en `api/` y `web/` → fallan las nuevas.
- [ ] **Step 3:** Implementar. Proteger con `@Roles('LX_VENTAS')` el cambio de estado de órdenes en la referencia, como demostración del guard (anotado en el código como demostración, no como regla de ORDERS).
- [ ] **Step 4:** `npm test` en verde en ambos (30 + nuevas; 4 + nuevas).
- [ ] **Step 5: Manual con los tres usuarios** (curl): `APP_DATA` y `LX_VENDEDOR` → 200 en `/api/orders`; `LX_CONSULTA` → 200 en `/api/orders` y 403 en el cambio de estado; contraseña mala → 401. Login en el navegador (Claude in Chrome) con `LX_VENDEDOR` → ve el listado de órdenes.

### Task 5: Sombra de ORDERS sobre la biblioteca común

**Files:**
- Create: `react/referencia/sombra/sombra_orders.py` (escenarios S1–S5 de `../formstoreact/pipeline/stage5_shadow/shadow_orders.py`, mismos casos y comparaciones, reescritos con `Sombra.plsql/codigo_error/consulta/api`)

**Interfaces:**
- Consumes: `sombra.lx_sombra.Sombra`, `iguales_dinero` (Task 1); API con login (Task 4); usuarios de Task 2.

- [ ] **Step 1:** Reescribir los escenarios. El camino legado ejecuta el mismo PL/SQL/DML que el original (bloques anónimos con binds OUT en lugar de etiquetas de sqlplus). Cabecera: efectos en la BD (órdenes desechables Paid, stock del producto 1).
- [ ] **Step 2:** Con la API levantada y `LX_SOMBRA_USUARIO=LX_VENDEDOR`: `.venv/bin/python react/referencia/sombra/sombra_orders.py` → mismo número de casos que el original (31) y **0 diferencias**, código de salida 0; `RESULTADOS_SOMBRA_ORDERS.md` generado junto al script.
- [ ] **Step 3:** Con la API detenida → código de salida ≠ 0.

### Task 6: Plantilla de la aplicación (sin cafetería)

**Files:**
- Create: `react/plantillas/aplicacion/api/` (de la referencia: `main.ts`, `oracle.service.ts`, `auth/`, filtro de errores ORA genérico — `ORA-20000..20999` → 409 `{code, message}` —, `health`, Swagger, `package.json`/`package-lock.json`, `tsconfig.json`; sin `orders/`)
- Create: `react/plantillas/aplicacion/web/` (de la referencia: layout, login, inicio, `api.ts` genérico, páginas de error, `components/ui`, `data-table`, `LICENSE` de shadcn-admin; menú lateral vacío; sin `features/orders`, `routes/_app/ordenes`)
- Create: `react/plantillas/sombra_PLANTILLA.py`
- Create: `react/plantillas/{TRAZABILIDAD.md,PRUEBAS.md,PENDIENTES.md,MEJORAS_SEGURIDAD.md,PATRONES_NUEVOS.md}`

**Interfaces:**
- Produces: marcadores que la skill reemplaza: `LX-PLANTILLA` (alias en minúsculas con guiones), `LX Plantilla` (nombre visible), `lx-plantilla` (nombre de paquete npm). `TRAZABILIDAD.md` con columnas `| Id | Elemento | Destino | Sombra | Estado |` y una fila de ejemplo `` `TRIGGER:FORM.WHEN-NEW-FORM-INSTANCE` `` (compatible con `cobertura.ids_trazabilidad`). `sombra_PLANTILLA.py` muestra un caso que compara `s.plsql(...)` con `s.api(...)` y uno con `bind_items`.

- [ ] **Step 1:** Armar la plantilla desde la referencia quitando ORDERS.
- [ ] **Step 2: Verificar en una copia** en el scratchpad (la plantilla queda sin `node_modules`): `npm install && npm run build && npm test` en `api/` y `web/` → en verde; API arriba, login con `APP_DATA` → 200; la web abre `/login` y, tras entrar, el inicio con menú vacío.

### Task 7: Motor `react/`, skill y pruebas del motor

**Files:**
- Create: `react/GUIA_MIGRACION_REACT.md` (paralela a la de APEX; el paso 1 remite a la guía APEX, es común), `react/referencia/{LEEME.md,equivalencias.md,convenciones.md,seguridad.md,TRAZABILIDAD_ORDERS.md}`
- Modify: `react/README.md` (deja de ser "reservado")
- Create: `.claude/skills/migrar-react/SKILL.md`
- Create: `tests/test_motor_react.py`

**Interfaces:**
- Consumes: todo lo anterior. Contenido de equivalencias, flujo de la skill (8 pasos, máx. 3 ciclos de sombra), convenciones (rutas `api/src/<mod>/<form>/`, `web/src/features/<mod>/<form>/`, `routes/_app/<mod>/<form>`; paquete `<MOD>_<FORM>_PKG`; `clientes/<c>/react/convenciones.md`), seguridad y `PATRONES_NUEVOS.md`: spec §6, §8, §10, §11, §12a.
- Produces: skill `migrar-react` con argumentos `<cliente> <MÓDULO> [<FORM>]`.

- [ ] **Step 1: Pruebas que fallan** en `tests/test_motor_react.py` (mismo estilo que `tests/test_motor_apex.py`):
  - `test_archivos_del_motor` (todos los archivos de esta tarea, Task 6 y `sombra/lx_sombra.py`)
  - `test_skill_frontmatter` (`name: migrar-react`, `description:` no vacía)
  - `test_rutas_de_la_skill_existen` (rutas `` `react/...` `` y `` `sombra/...` `` citadas en la skill y la guía existen)
  - `test_plantilla_trazabilidad_compatible` (`TRIGGER:FORM.WHEN-NEW-FORM-INSTANCE` ∈ `ids_trazabilidad`)
  - `test_plantilla_sin_cafeteria`: ningún archivo de texto de `react/plantillas/` (sin `node_modules`, sin `LICENSE`) ni la skill contiene, sin distinguir mayúsculas, `orders`, `order_items`, `pkg_orders`, `pkg_pricing`, `cafeter`, `app_data`, `statues`, `formstoreact`
- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_motor_react.py` → FAIL.
- [ ] **Step 3:** Escribir guía, referencias, README y skill. En `LEEME.md`: índice de patrones (archivo y línea aprox.) y la elección de conexión de Task 4.
- [ ] **Step 4:** `.venv/bin/pytest -q` → todo en verde.

### Task 8: Piloto CATEGORIAS con la skill

- [ ] **Step 1:** `/migrar-react formstoreact <MÓDULO de CATEGORIES_FORM> CATEGORIES_FORM` (módulo según `clientes/formstoreact/salida/informes/`). La primera vez crea `clientes/formstoreact/react/aplicacion/` desde la plantilla.
- [ ] **Step 2: Aceptación:** API y web compilan y pasan pruebas; `legacy-extractor cobertura …/CATEGORIES_FORM.json …/TRAZABILIDAD.md` → `Faltan (0)` / `Sobran (0)`; sombra en 0 diferencias **o** fila "sombra: no aplica, solo CRUD" justificada; `PRUEBAS.md` recorrida en el navegador contra el Forms de la VM, lo no visible confirmado por el usuario.
- [ ] **Step 3:** Corregir guía/skill/plantilla con lo aprendido (y anotar en `PATRONES_NUEVOS.md` lo que no tenía ejemplo).

### Task 9: Piloto ORDERS con la skill (desde la plantilla)

- [ ] **Step 1:** `/migrar-react formstoreact <MÓDULO> ORDERS`. La skill solo usa la referencia como patrones; no copia `orders/` entero.
- [ ] **Step 2: Aceptación:** como Task 8, más: sombra con los escenarios de `react/referencia/sombra/sombra_orders.py` adaptados a las rutas del cliente → 0 diferencias; trazabilidad comparada con `../formstoreact/docs/REGLAS_DE_NEGOCIO.md` (cada uno de los 22 triggers con el mismo destino PL/SQL/API/interfaz, o diferencia explicada).
- [ ] **Step 3:** Ajustes como en Task 8.

### Task 10: Piloto MAIN_MENU y cierre del paso 12

- [ ] **Step 1:** `/migrar-react formstoreact <MÓDULO> MAIN_MENU`: menú lateral con los formularios migrados; los `CALL_FORM` a formularios no migrados → `PENDIENTES.md`. Sin roles inventados.
- [ ] **Step 2: Aceptación:** `cobertura` en 0/0; navegación probada en el navegador.
- [ ] **Step 3: Cierre:** `context.md` (§1, §4 con `react/` y `sombra/`, §8 paso 12, §9), `CLAUDE.md` (`react/`, `sombra/`, skill `migrar-react`, comandos `npm`), `react/README.md`. Anotar en §8 el siguiente cambio: sombra en APEX (camino moderno = paquete) y `PATRONES_NUEVOS.md` para APEX.
- [ ] **Step 4:** `.venv/bin/pytest -q` en verde; resumen al usuario (qué quedó migrado y probado, qué quedó pendiente); **detenerse y esperar aprobación**.
