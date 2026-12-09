# Diseño — Migración de Oracle Forms a React + NestJS con skills de IA

Fecha: 2026-12-06. Estado: listo para aprobación (revisado por un agente constructor; dudas resueltas con el usuario). Hermano de
`docs/superpowers/specs/2026-12-05-migracion-apex-design.md` (paso 11); todo lo que ese diseño decidió para "los
destinos de migración" en general (herramienta interna, cliente real, NDA, cuentas de BD, recomendación de mejora)
vale aquí igual y no se repite.

## 1. Intención y por qué

legacy-extractor ya tiene un destino de migración: APEX (`apex/` + skill `migrar-apex`). El cliente elige el
destino; el segundo es **React + NestJS**. Hoy `react/README.md` solo lo reserva. Este diseño construye el motor
`react/` y la skill `migrar-react` con la misma forma que el de APEX, tomando como base lo que ya existe y está
validado en `../formstoreact` (módulo ORDERS de la cafetería migrado a React + NestJS, modo sombra 31/31).

## 2. Decisiones del usuario (2026-12-06)

- Mismo esquema que el motor APEX: guía, equivalencias, convenciones, referencia, plantillas y skill.
- Lo que existe en `formstoreact` se trae aquí (copiado: `formstoreact` es de solo lectura).
- **Pila fija para todos los clientes: la de formstoreact.** NestJS 12 (ESM, compilado a CommonJS, Node 24) +
  node-oracledb thin; React 19 + Vite 8 + TanStack Router/Query/Table + shadcn/ui sobre la plantilla shadcn-admin;
  Jest (API), Vitest (web). Sin paso de adaptación de pila por cliente.
- **Enfoque A:** referencia (copia limpia de formstoreact) **y** plantilla aparte (esqueleto vacío) de la que nace
  la app de cada cliente.
- **Modo sombra obligatorio** para todo formulario que invoque PL/SQL o reimplemente reglas: los mismos escenarios
  por la BD y por la API, comparados; el formulario solo cuenta como migrado con **0 diferencias**. Además se
  recorre `PRUEBAS.md` en el navegador contra el Forms de la VM, como en APEX.
- Heredado del diseño APEX: autenticación con **cuentas de BD** (lo más fiel a Forms) + recomendación de mejora en
  `MEJORAS_SEGURIDAD.md`; una aplicación por cliente; la herramienta es interna y al cliente solo se le entrega el
  resultado.

## 3. Objetivos, no-objetivos, anti-objetivos

**Objetivos**
- Skill `migrar-react` que, para un módulo (o formulario) de un cliente, produce: módulo NestJS + pantallas React
  agregados a la app del cliente, paquete PL/SQL solo si hace falta lógica nueva, trazabilidad, escenarios de
  sombra y resultado de pruebas.
- `react/` con guía, equivalencias Forms → React/NestJS (cada fila con un ejemplo real de `react/referencia/`),
  convenciones, seguridad, referencia y plantillas.
- Piloto sobre formstoreact (cliente `formstoreact`, ya cargado en `lx-oracle`).

**No-objetivos**
- Otras pilas, o elegir pila por cliente.
- Reports (`.rdf`): a `PENDIENTES.md`, como en APEX.
- Cambiar el extractor (`analizar`, `todo`, informes): sigue determinista y sin IA. `cobertura` se reutiliza tal cual.
- Despliegue en producción (contenedores, CI del cliente): la entrega es código que compila, pasa pruebas y corre en
  local.
- Arreglar o modificar `formstoreact`.

**Anti-objetivos (fracaso aunque "funcione")**
- Algo del formulario que se pierda en silencio (todo id de `cobertura` con fila en `TRAZABILIDAD.md`).
- Dar un formulario por migrado sin sombra en 0 diferencias (si aplica) y sin abrirlo en el navegador.
- Reescribir en TypeScript reglas que ya viven en paquetes o triggers de la BD.
- Que llegue al cliente algo de la cafetería (rutas, textos, ORDERS) o de este proyecto.
- Inventar tablas, columnas o reglas.

## 4. Enfoques considerados

| Enfoque | Qué es | A favor | En contra |
|---|---|---|---|
| **A. Referencia + plantilla (elegido)** | `referencia/` = ORDERS de formstoreact; `plantillas/aplicacion/` = esqueleto vacío que se copia por cliente | Misma forma que APEX; la plantilla se verifica una vez; el cliente nunca recibe restos de la cafetería | Dos copias que mantener (referencia y plantilla) |
| B. Solo referencia | La skill copia ORDERS por cliente y le quita lo de ORDERS | Menos archivos | Limpieza manual en cada cliente; riesgo de restos de la demo en la entrega |
| C. Generador en el extractor | Un subcomando arma el esqueleto | Repetible | Mete en el extractor algo que no es análisis; más código |

## 5. Qué se trae de formstoreact

| De formstoreact | Destino aquí | Cambios |
|---|---|---|
| `api/` (sin `dist/`, `node_modules/`) | `react/referencia/api/` | Variables de entorno `LX_REACT_*` (§9) apuntando a `lx-oracle` (:1522); autenticación de §8 |
| `web/` (sin `dist/`, `node_modules/`, `.tanstack/`) | `react/referencia/web/` | Ídem; pantalla de login |
| `pipeline/stage5_shadow/shadow_orders.py` | `react/referencia/sombra/sombra_orders.py` | Reescrito sobre la biblioteca común de sombra (§7); mismos escenarios y comparaciones |
| `pipeline/stage4_validate/tests/test_orders_equivalence.py` | `react/referencia/sombra/` (casos de referencia) | Solo como fuente de escenarios |
| `docs/REGLAS_DE_NEGOCIO.md` | `react/referencia/TRAZABILIDAD_ORDERS.md` | Reexpresado en el formato de `plantillas/TRAZABILIDAD.md` con los ids de `cobertura` |
| `docs/LIMITACIONES.md` (comportamiento de Forms no replicado) | `react/referencia/equivalencias.md` | Filas "sin equivalente → PENDIENTES" |
| `ATRIBUCION.md`, `LICENSE-MIT-0`, `web/LICENSE` | `react/ATRIBUCION.md` + licencias | Añadir lo copiado/adaptado en este paso |
| `legacy/`, `docker/`, `scripts/`, `pipeline/stage1_parse/` | **No se traen** | `lx-oracle` ya carga APP_DATA con `pkg_orders`/`pkg_pricing`; los `.fmb` ya están convertidos; el extractor reemplaza a stage1 |

## 6. Estructura

```
react/                                    motor (en git)
  README.md                               qué es, requisitos, cómo invocar la skill
  GUIA_MIGRACION_REACT.md                 paso a paso (personas y skill), paralelo a la guía APEX
  ATRIBUCION.md + licencias
  referencia/
    LEEME.md                              índice: dónde está cada patrón en api/ y web/; lecciones aprendidas
    equivalencias.md  convenciones.md  seguridad.md
    api/  web/                            ORDERS de formstoreact (§5), compila y pasa sus pruebas
    sombra/sombra_orders.py               sombra de ORDERS sobre la biblioteca común
  plantillas/
    aplicacion/api/                       NestJS: OracleService, filtro de errores ORA, salud, Swagger, autenticación (§8)
    aplicacion/web/                       shadcn-admin: login, inicio, menú lateral vacío, cliente api.ts, páginas de error
    sombra_PLANTILLA.py                   esqueleto de escenarios por formulario
    TRAZABILIDAD.md  PRUEBAS.md  PENDIENTES.md  MEJORAS_SEGURIDAD.md
.claude/skills/migrar-react/SKILL.md      la skill; remite a react/
sombra/lx_sombra.py                       biblioteca común del modo sombra, compartida por React y APEX (§7)
tests/test_motor_react.py                 como test_motor_apex.py: archivos, frontmatter, rutas citadas

clientes/<c>/react/                       salida por cliente (fuera de git)
  aplicacion/api/  aplicacion/web/        la única app del cliente (nace de la plantilla)
  <MÓDULO>/
    sql/                                  solo PL/SQL nuevo (<MOD>_<FORM>_PKG), si hace falta
    sombra/sombra_<form>.py  RESULTADOS_SOMBRA_<FORM>.md
    TRAZABILIDAD.md  PRUEBAS.md  PENDIENTES.md
  MEJORAS_SEGURIDAD.md
```

Dentro de la app: un módulo NestJS por formulario en `api/src/<mod>/<form>/` (controller, service, dto,
`rules.ts` solo con reglas reimplementadas del `.fmb`); en web, `src/features/<mod>/<form>/` y rutas
`src/routes/_app/<mod>/<form>...`; el menú lateral se arma con los formularios migrados (y con el `.mmb` cuando
se migra el menú).

## 7. Modo sombra

- **Obligatorio** si el formulario invoca PL/SQL (paquetes, funciones, triggers de BD que se disparan) o tiene
  reglas reimplementadas en `rules.ts`. Un formulario de solo CRUD sin reglas queda exento y la fila de la
  trazabilidad lo dice (`sombra: no aplica, solo CRUD`); igual pasa por `PRUEBAS.md`.
- **Dos caminos independientes por escenario:**
  - *Legado:* el PL/SQL/DML exacto que ejecutan los triggers del formulario, ejecutado por Oracle con
    **python-oracledb** desde `.venv` (dependencia ya aprobada); distinto driver que la API (node-oracledb), por lo
    que no comparten errores de acceso. *Decisión de diseño:* sustituye al `sqlplus` en el contenedor de
    formstoreact, porque aquí el proyecto ya tiene oracledb y no depende del nombre del contenedor.
  - *Moderno:* la API NestJS por HTTP, autenticada como el mismo usuario de BD.
- Compara valores devueltos, códigos de error (ORA-200xx deben fallar en ambos con el mismo código) y el estado
  de las filas afectadas.
- `sombra/lx_sombra.py` en la raíz del proyecto (solo stdlib + oracledb), **compartida por los dos destinos**
  (decisión del usuario 2026-12-06): carga `.env`, conexión, registro de escenarios, comparación, informe
  `RESULTADOS_SOMBRA_<FORM>.md`, código de salida = número de diferencias. El camino moderno se elige: HTTP con
  sesión contra la API (React) o llamada directa al paquete `<MOD>_<FORM>_PKG` (APEX). Cada `sombra_<form>.py`
  solo declara escenarios. En este paso solo se implementa y prueba el camino HTTP; el de paquete se agrega en el
  cambio de APEX (§13).
- Efectos en la BD: los escenarios crean datos desechables, como en formstoreact; cada script lo documenta en
  su cabecera. Solo se ejecuta contra `lx-oracle`, nunca contra la BD del cliente.
- Los escenarios salen de los triggers del modelo y de las reglas de la BD; los de ORDERS se toman de
  formstoreact (son la respuesta esperada del piloto).
- **Qué ejecuta el camino legado (decisión del usuario 2026-12-06):** solo lo que vive en la BD (paquetes,
  funciones, triggers de BD) y el código de los triggers/unidades del `.fmb` con **un único cambio mecánico**:
  `:BLOQUE.ITEM` → parámetro (bind). La IA no traduce ni reescribe lógica para el camino legado. Lo que dependa
  de built-ins de Forms (`MESSAGE`, `FORM_TRIGGER_FAILURE`, `GO_BLOCK`, `SET_ITEM_PROPERTY`…) no lo cubre la
  sombra: la fila de la trazabilidad dice `sombra: no cubre (built-in <X>)` y se comprueba en el navegador
  contra el Forms de la VM (`PRUEBAS.md`).

## 8. Autenticación con cuentas de BD (plantilla)

formstoreact no tiene login: la API usa una sola cuenta (`app_data`). Fase 1 replica Forms: cada persona entra
con su usuario de BD.

- `POST /api/auth/login {usuario, contrasena}` abre una conexión con esas credenciales; si Oracle la acepta, la
  sesión queda creada. Cookie `httpOnly`, `SameSite=Strict`, con un id de sesión opaco; `POST /api/auth/logout`
  la cierra. Rutas protegidas por un guard; las páginas de React redirigen a `/login`.
- Las operaciones corren **como el usuario de BD** (como en Forms): `USER`, roles de sesión y privilegios
  funcionan igual que en Forms, y los objetos del dueño se alcanzan con sus sinónimos/grants (como hoy).
  *Decisión de diseño:* pool heterogéneo de node-oracledb (`homogeneous: false`) o, si thin no lo admite, una
  conexión por petición con las credenciales de la sesión. Credenciales solo en memoria del servidor, con
  caducidad por inactividad; nunca en el navegador ni en disco. `SUPUESTO:` soporte de pool heterogéneo en modo
  thin; se verifica al armar la plantilla y la elección queda en `react/referencia/LEEME.md`.
- Roles de menú → guard de NestJS que consulta los roles del usuario (`SESSION_ROLES`, al conectar como el
  usuario no hace falta `DBA_ROLE_PRIVS`) y el menú de React oculta lo no autorizado.
- `seguridad.md` lo documenta; `MEJORAS_SEGURIDAD.md` lleva la recomendación ya escrita en
  `apex/referencia/seguridad.md` §5 (IdP/OIDC, roles de aplicación, usuario técnico de mínimo privilegio).
- **Usuarios de prueba (aprobado por el usuario 2026-12-06):** script nuevo en `docker/sql/` que crea en
  `lx-oracle` (FREEPDB1) `LX_VENDEDOR` (con rol `LX_VENTAS`) y `LX_CONSULTA` (sin el rol), con los grants y
  sinónimos hacia `APP_DATA` que tendría un usuario de Forms. Idempotente; contraseñas desde `.env`, nunca en el
  script. La API escribe los objetos **sin calificar** (`ORDERS`, `pkg_orders`), como Forms, y resuelve por
  sinónimos. Se prueba con los tres: `APP_DATA` (dueño), `LX_VENDEDOR` y `LX_CONSULTA` (acceso denegado donde
  haga falta el rol).

## 9. Entorno local

- Node 24 y npm 11 ya están en la Mac. BD: `lx-oracle` (FREEPDB1, :1522), la misma del motor APEX y del Forms de
  la VM. Nada nuevo que instalar salvo las dependencias npm.
- **`npm install` descarga paquetes:** se pide aprobación antes de ejecutarlo (regla del proyecto), una vez para la
  referencia y la plantilla. Las versiones se fijan con el `package-lock.json` de formstoreact. No se agregan
  dependencias npm nuevas sin aprobación (la sesión de §8 se hace con lo que trae NestJS/Express o a mano).
- Variables en el `.env` de la raíz (fuera de git): `LX_REACT_DB_DSN` (por defecto `localhost:1522/FREEPDB1`),
  `LX_REACT_API_PORT` (3100), `LX_REACT_WEB_PORT` (5273), `VITE_API_URL`. Puertos distintos de formstoreact
  (3000/5173) para poder correr ambos. Las credenciales las escribe el usuario al iniciar sesión; la sombra usa
  `LX_REACT_SOMBRA_USUARIO`/`_CONTRASENA`.
- `node_modules/`, `dist/`, `.tanstack/` fuera de git (`.gitignore`).
- **Licencias en la entrega** (*decisión de diseño*): `aplicacion/web/LICENSE` de shadcn-admin (MIT) se conserva
  en la plantilla y en la app del cliente, porque la licencia lo exige; es de un tercero, no de este proyecto. Lo
  derivado de aws-samples es MIT-0 y no exige aviso. Nada más de `react/ATRIBUCION.md` va al cliente.

## 10. Equivalencias (borrador de `referencia/equivalencias.md`)

| Forms | React + NestJS | Ejemplo en `referencia/` |
|---|---|---|
| Bloque sobre tabla, 1 registro | Pantalla de detalle + `GET/POST/PUT/DELETE /api/<mod>/<form>` | `web/src/features/orders/order-detail.tsx` |
| Bloque multirregistro | Tabla TanStack (`components/data-table`) con edición en línea | `orders-list.tsx` |
| Maestro-detalle (relación) | Detalle + líneas en la misma pantalla; guardado conjunto en `POST .../commit` (una transacción) | `order-detail.tsx`, `orders.service.ts` |
| Bloque de control | Estado local del componente | `order-detail.tsx` (CTRL) |
| Ítem texto/lista/casilla/radio | Componentes shadcn/ui; valores de `elementos_lista` | `common.tsx` |
| Obligatorio, longitud, máscara | DTO con class-validator (API) + validación del formulario (web) | `dto.ts` |
| LOV / grupo de registros | `GET /api/<mod>/<form>/lov/<nombre>` + selector | SUPUESTO: sin ejemplo en ORDERS si no lo hay |
| `WHEN-VALIDATE-*` que llama a la BD | Validación en el service que invoca el paquete; error 409 `{code,message}` | `oracle-error.filter.ts` |
| `PRE-INSERT/UPDATE/DELETE`, `ON-*` | Service: invoca el paquete o reimplementa en `rules.ts` con `// Origen:` solo si era lógica del `.fmb` | `rules.ts` |
| Triggers de BD | Nada: se disparan solos | `trg_items_*` |
| `POST-QUERY` | Columna calculada en la consulta del service | `orders.service.ts` |
| `WHEN-BUTTON-PRESSED` | Botón + llamada a la API | botones de estado |
| `COMMIT_FORM`, cambios pendientes | Estado "sucio" en React; guardado explícito; navegación bloqueada con cambios | `order-detail.tsx` |
| Alertas / `MESSAGE` / ORA-200xx | Diálogo/toast; errores localizados por código mostrando el mensaje original | `lib/api.ts` |
| `CALL_FORM` / `OPEN_FORM` / `NEW_FORM` | Navegación de TanStack Router (modal o ruta) con parámetros de búsqueda | SUPUESTO |
| `:GLOBAL.*`, `:PARAMETER.*` | Contexto de React / parámetros de ruta; en la API, sesión | SUPUESTO |
| Unidades de programa / `.pll` | Si son de BD: se invocan. Si son de cliente: `rules.ts` o paquete nuevo `<MOD>_<FORM>_PKG` | `rules.ts` |
| Menú (`.mmb`) | Menú lateral de shadcn-admin + guard por rol | plantilla |
| `USER` en PL/SQL | Igual que en Forms (la conexión es del usuario) | §8 |
| Bloqueo de registro, modo consulta, foco por `WHEN-VALIDATE-ITEM`, teclas de función | Sin equivalente fiel → `PENDIENTES.md` con razón | `docs/LIMITACIONES.md` de formstoreact |

Lo no verificado con un ejemplo real queda `SUPUESTO:` y se confirma en el piloto.

## 11. Flujo de la skill (por formulario)

Argumentos `<cliente> <MÓDULO> [<FORM>]`, como `migrar-apex`.

1. **Contexto:** `datos_informe.json`, manifiesto, `modelo/formulario/<FORM>.json` (+ XML si hace falta);
   columnas y constraints reales de la BD.
2. **Trazabilidad primero:** una fila por id de `legacy-extractor cobertura`, destino según `equivalencias.md`
   (incluye columna sombra: escenario que lo cubre / no aplica).
3. **App (primera vez por cliente):** copiar `react/plantillas/aplicacion/` a `clientes/<c>/react/aplicacion/`,
   reemplazar los marcadores de nombre del cliente, `npm install` (con aprobación), `npm test` y build en verde.
4. **API:** módulo NestJS del formulario copiando el patrón de `referencia/api/`; PL/SQL nuevo en `sql/` solo si
   hace falta, compilado sin errores. `npm run build` + `npm test` en verde.
5. **Web:** pantallas copiando `referencia/web/`; `npm run build` + `npm test` en verde.
6. **Sombra:** escenarios en `sombra/sombra_<form>.py` → 0 diferencias. Máximo **3 ciclos** de corrección por
   formulario; después se detiene, deja el formulario `pendiente` con las diferencias en `PENDIENTES.md` y
   pregunta. Nunca se ajusta un escenario para que coincida sin razón escrita.
7. **Navegador:** levantar API y web, abrir con Claude in Chrome, recorrer `PRUEBAS.md` contra el Forms de la VM;
   lo que no pueda ver, lo confirma el usuario.
8. **Cierre:** `cobertura` en `Faltan (0)`/`Sobran (0)`; `PENDIENTES.md` y `MEJORAS_SEGURIDAD.md` al día; resumen.

Límites como en `migrar-apex`: fuera de `clientes/<c>/react/` solo lee; solo `lx-oracle`; reports a pendientes.

## 12. Piloto (cliente `formstoreact`)

1. Referencia: `react/referencia/` compila, Jest/Vitest en verde, la sombra de ORDERS da 31/31 contra
   `lx-oracle` con login de §8.
2. Plantilla: copia vacía compila, pasa pruebas, arranca, login con `APP_DATA` funciona.
3. Skill sobre CATEGORIAS (CRUD simple; sombra si tiene reglas, si no exento).
4. Skill sobre ORDERS **desde la plantilla, sin mirar la solución hecha en la referencia más allá de los
   patrones**: sombra con los escenarios de formstoreact en 0 diferencias; trazabilidad comparada con
   `REGLAS_DE_NEGOCIO.md`.
5. Skill sobre MAIN_MENU (menú lateral y navegación). *Decisión de diseño:* MAIN_MENU es un `.fmb` con
   `CALL_FORM` y sin roles en el modelo, así que no se inventan reglas de rol; el guard por rol se verifica al
   armar la plantilla (prueba Jest + prueba manual con los usuarios de §8), no en el piloto.
6. Ajustar equivalencias, guía y skill con lo aprendido; actualizar `context.md` §1/§4/§8/§9 y `CLAUDE.md`.

## 12a. Sirve para cualquier cliente

formstoreact es solo la referencia y el piloto; el motor no depende de él.
- La skill recibe `<cliente> <MÓDULO> [<FORM>]` y trabaja sobre la salida de legacy-extractor de ese cliente
  (`clientes/<c>/salida/`), su esquema cargado en `lx-oracle` y sus usuarios/roles (paso 1 de la guía APEX,
  común a los dos destinos). `LX_VENDEDOR`/`LX_CONSULTA` son solo para probar la plantilla y la cafetería.
- La plantilla y la skill no contienen nada de la cafetería: `tests/test_motor_react.py` falla si
  `react/plantillas/` o `.claude/skills/migrar-react/` mencionan `ORDERS`, `pkg_orders`, `cafeter`, `APP_DATA`,
  etc. Lo propio del cliente (nombres, esquema, puertos si chocan) va en `clientes/<c>/react/convenciones.md`.
- Los escenarios de sombra de cada formulario salen del modelo de ese cliente (triggers, paquetes, riesgos);
  los de ORDERS son solo el ejemplo de cómo se escriben.
- **Patrones sin ejemplo** (un cliente real tendrá LOV, `CALL_FORM`, `:GLOBAL`, `.pll`, varios esquemas… que
  ORDERS no tiene): la skill los resuelve en el código del cliente, los marca `SUPUESTO:` en su trazabilidad y los
  anota en `clientes/<c>/react/PATRONES_NUEVOS.md` (qué, dónde, cómo se verificó). La skill no toca `react/`;
  una persona promueve el patrón a `referencia/` y `equivalencias.md` después de verificarlo. Así el motor
  mejora cliente a cliente sin que un cliente ensucie la referencia. Lo mismo se propone para APEX en el
  siguiente cambio.
- Varios esquemas en un cliente: se decide por cliente y se anota en su `convenciones.md` (como en APEX).

## 13. Cambios en el proyecto

- `react/` reemplaza su README de reservado; nueva skill; `tests/test_motor_react.py`.
- `context.md`: nuevo paso del plan (paso 12 — Migración a React + NestJS) y §9; `CLAUDE.md`: mencionar `react/`
  y la skill. `.gitignore`: `node_modules/`, `dist/`, `.tanstack/`.
- Sin cambios en el código del extractor.
- **Siguiente cambio, aparte (aprobado en principio 2026-12-06):** sombra obligatoria también en APEX, con camino
  moderno = llamada al paquete `<MOD>_<FORM>_PKG`. Cubre las reglas, no el armado de la página (eso sigue en
  `PRUEBAS.md` en el navegador). Toca la guía APEX, la skill `migrar-apex` y sus plantillas.

## 14. Qué queda para quien construya

- Texto exacto de la guía, la skill, `convenciones.md` y `LEEME.md`.
- Marcadores de nombre en la plantilla (equivalentes a `LX-PLANTILLA`).
- Implementación concreta de la sesión (§8) dentro de lo que ya trae la pila.
- Cómo se levanta/detiene la app del cliente (scripts mínimos o `npm run dev` documentado).
- Orden fino de tareas del plan.
