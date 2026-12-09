---
name: migrar-react
description: Migra un módulo (o un formulario) de un cliente de Oracle Forms a React 19 + NestJS 12 sobre la misma BD, con login por cuentas de BD, modo sombra (BD frente a API, 0 diferencias), trazabilidad completa y pruebas de equivalencia, a partir de la salida de legacy-extractor. Usar cuando se pida "migra el módulo X a React", "pasa el formulario Y a React/NestJS" o "/migrar-react <cliente> <MÓDULO> [<FORM>]".
---

# Migrar Forms → React + NestJS

Argumentos: `<cliente> <MÓDULO> [<FORM>]`. Sin `<FORM>`, se migran todos los formularios del módulo en el orden
del informe. Si falta algo, pídelo y lista lo disponible (`ls clientes/<cliente>/salida/informes`).

Antes de empezar lee: `react/GUIA_MIGRACION_REACT.md` (el flujo), `react/referencia/equivalencias.md`,
`react/referencia/convenciones.md`, `react/referencia/seguridad.md` y `react/referencia/LEEME.md` (dónde está
cada patrón en `react/referencia/api/` y `react/referencia/web/`, y lo aprendido). Sombra: `sombra/lx_sombra.py`
y el ejemplo de `react/referencia/sombra/`.

## Principios (no negociables)

1. **La BD es la fuente de verdad.** Los paquetes y triggers que ya existen se invocan, no se reescriben en
   TypeScript.
2. **Fase 1 = replicar, no mejorar.** Mismo comportamiento, mensajes y reglas que el Forms. Las mejoras van a
   `MEJORAS_SEGURIDAD.md` o `PENDIENTES.md`, no al código.
3. **Origen de cada regla reimplementada:** `// Origen: <trigger o unidad>` en TypeScript, `-- Origen: ...` en
   PL/SQL.
4. **Nada se pierde en silencio:** todo id de `legacy-extractor cobertura` tiene fila en `TRAZABILIDAD.md`, con
   destino, columna Sombra y estado (`migrado`, `pendiente` o `no migrado: <razón>`).
5. **No inventar:** tablas, columnas, reglas, roles y valores salen del modelo, del XML o de la BD. Lo no
   verificado se marca `SUPUESTO:`.
6. **Nada se da por migrado** sin sombra en 0 diferencias (si aplica) y sin abrirlo en el navegador.
7. **Copia patrones, no código del ejemplo:** la forma sale de `react/referencia/`; nombres, rutas y textos del
   ejemplo nunca llegan al cliente. Un patrón que la referencia no tiene se resuelve en el código del cliente, se
   marca `SUPUESTO:` en la trazabilidad y se anota en `clientes/<c>/react/PATRONES_NUEVOS.md`.
8. **SQL sin calificar** (sinónimos, como Forms) y la API conectada como el usuario de la sesión.
9. **Interfaz tal cual y paginación estándar.** Etiquetas, títulos, botones y opciones del menú se copian del
   Forms sin traducir ni renombrar; el menú muestra solo las opciones del menú de Forms, nunca `MOD_*`. La
   navegación entre registros usa la paginación estándar, no botones propios. **Todo bloque sobre tabla de un
   registro se migra como listado paginado + formulario modal** para alta, cambio y borrado; los botones
   first/PRE/Next/last del Forms no se copian (convenciones: Menú, Interfaz tal cual, Listado + modal).

## Flujo por formulario

Salida en `clientes/<cliente>/react/` (ver convenciones): `aplicacion/` (la única app), `<MÓDULO>/sql/`,
`<MÓDULO>/sombra/`, `<MÓDULO>/TRAZABILIDAD.md`, `<MÓDULO>/PRUEBAS.md`, `<MÓDULO>/PENDIENTES.md`,
`MEJORAS_SEGURIDAD.md`, `PATRONES_NUEVOS.md`, `convenciones.md`. Plantillas en `react/plantillas/`.

1. **Contexto:** `clientes/<c>/salida/informes/<MÓDULO>/datos_informe.json`, `migracion/manifiesto_<MOD>.json`,
   `modelo/formulario/<FORM>.json` (riesgos incluidos) y, si hace falta, el XML convertido. Columnas y
   constraints reales de `lx-oracle` (`DBA_TAB_COLUMNS`, `DBA_CONSTRAINTS`) con python-oracledb y las variables de
   `.env`.
2. **Trazabilidad antes de generar:** copiar `react/plantillas/TRAZABILIDAD.md`; una fila por id de
   `.venv/bin/legacy-extractor cobertura clientes/<c>/salida/modelo/formulario/<FORM>.json <TRAZABILIDAD.md>`,
   destino según `equivalencias.md`, columna Sombra decidida ya (qué escenario lo cubre, `no aplica` o
   `no cubre (built-in <X>)`).
3. **App (solo la primera vez por cliente):** si no existe `clientes/<c>/react/aplicacion/`, copiar
   `react/plantillas/aplicacion/` (sin `node_modules`), reemplazar `LX-PLANTILLA` / `LX Plantilla` /
   `lx-plantilla` según `convenciones.md` (también en los `package-lock.json`), crear `aplicacion/.env` desde
   `.env.example` (puertos libres: la referencia usa 3100/5273) y en `api/` y `web/`: `npm ci && npm run build && npm test`. `npm ci` descarga
   paquetes: **pide aprobación al usuario** antes de la primera vez.
4. **API:** `api/src/<mod>/<form>/` copiando el patrón de `react/referencia/api/` (índice en `react/referencia/LEEME.md`; controller, service
   con `db.run`, `dto.ts`, `rules.ts` solo si hay reglas del `.fmb`) y registrarlo en `api/src/main.ts`. Errores
   ORA-20xxx → 409 los traduce el filtro de la plantilla; agrega su título en `BUSINESS_ERRORS`
   (`web/src/lib/api.ts`). Roles de BD que habilitan acciones → `@Roles('<ROL>')`, solo si el modelo o la BD lo
   muestran. PL/SQL nuevo, solo si hace falta, en `<MÓDULO>/sql/` compilado sin errores en `lx-oracle`.
   Pruebas Jest de cada regla reimplementada. `npm run build && npm test` en verde.
5. **Web:** `web/src/features/<mod>/<form>/` y `web/src/routes/_app/<mod>/<form>...` copiando
   `react/referencia/web/` (pantallas del índice de `react/referencia/LEEME.md`); opción del menú de Forms (etiqueta tal cual, sin grupo `MOD_*`) en `web/src/components/layout/data/sidebar-data.ts`.
   `npm run build && npm test` en verde (tras agregar rutas, el plugin de Vite regenera `routeTree.gen.ts`).
6. **Sombra:** copiar `react/plantillas/sombra_PLANTILLA.py` a `<MÓDULO>/sombra/sombra_<form>.py`. Camino legado:
   solo lo que vive en la BD y el código del `.fmb` pasado por `bind_items` (único cambio: `:BLOQUE.ITEM` → bind);
   tú no traduces lógica para el camino legado. `NoCubre` → fila `no cubre (built-in <X>)` y caso en `PRUEBAS.md`.
   Documenta en la cabecera los datos desechables que crea. Con la API levantada y `LX_SOMBRA_*` apuntando a un
   usuario del cliente: 0 diferencias. **Máximo 3 ciclos** de corrección; después, el formulario queda `pendiente`,
   las diferencias van a `PENDIENTES.md` y preguntas. Nunca ajustes un escenario para que coincida sin razón
   escrita. Formulario solo CRUD sin reglas: `sombra: no aplica, solo CRUD`.
7. **Navegador:** API y web arriba; abrir con Claude in Chrome y recorrer `PRUEBAS.md` contra el mismo formulario
   en el Forms de la VM, comparando pantalla y estado de la BD. El inicio de sesión con contraseña lo hace el
   usuario si no puedes escribirla tú; lo que no puedas ver, pídele que lo confirme. Los casos que escriben en
   `lx-oracle` (altas, cambios, borrados) usan ids desechables, se dejan como estaban y se ejecutan con la
   aprobación del usuario. No lo marques igual por tu
   cuenta.
8. **Cierre:** `cobertura` en `Faltan (0)` y `Sobran (0)`; `PENDIENTES.md`, `MEJORAS_SEGURIDAD.md` y
   `PATRONES_NUEVOS.md` al día. Resumen al usuario: qué quedó migrado y probado, qué quedó pendiente y por qué.

## Límites

- Fuera de `clientes/<cliente>/react/` solo lees; no modificas el extractor, `react/`, `sombra/` ni otros
  clientes.
- Solo la BD local (`lx-oracle`) para compilar y para la sombra. En la BD del cliente, solo lo que el usuario pida
  y con el acceso que dé (paso 4 de la guía).
- Credenciales solo en `.env`; nunca en archivos del cliente ni en la salida.
- Reports (`.rdf`) no se migran con esta skill: van a `PENDIENTES.md`.
