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
3. **Origen de cada regla reimplementada:** `// Origen: <id de la trazabilidad, p. ej. TRIGGER:B01.POST-QUERY>` en TypeScript, `-- Origen: ...` en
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
`<MÓDULO>/sombra/`, `<MÓDULO>/generado/` (de `generar`), `<MÓDULO>/TRAZABILIDAD_<FORM>.md` (a mano), `<MÓDULO>/PRUEBAS.md`, `<MÓDULO>/PENDIENTES.md`,
`MEJORAS_SEGURIDAD.md`, `PATRONES_NUEVOS.md`, `convenciones.md`. Plantillas en `react/plantillas/`.

1. **Contexto:** `clientes/<c>/salida/informes/<MÓDULO>/datos_informe.json`, `migracion/manifiesto_<MOD>.json`,
   `modelo/formulario/<FORM>.json` (riesgos incluidos) y, si hace falta, el XML convertido. Columnas y
   constraints reales de `lx-oracle` (`DBA_TAB_COLUMNS`, `DBA_CONSTRAINTS`) con python-oracledb y las variables de
   `.env`.
2. **App (solo la primera vez por cliente):** si no existe `clientes/<c>/react/aplicacion/`, copiar
   `react/plantillas/aplicacion/` (sin `node_modules`), reemplazar `LX-PLANTILLA` / `LX Plantilla` /
   `lx-plantilla` según `convenciones.md` (también en los `package-lock.json`), crear `aplicacion/.env` desde
   `.env.example` (puertos libres: la referencia usa 3100/5273) y en `api/` y `web/`: `npm ci && npm run build && npm test`. `npm ci` descarga
   paquetes: **pide aprobación al usuario** antes de la primera vez.
3. **Generar primero:** lo mecánico (listado paginado + modal, DML, LOV, maestro-detalle, patrones del catálogo)
   lo escribe el generador, no tú:
   `.venv/bin/legacy-extractor clasificar clientes/<c>/salida [--cliente clientes/<c>/config]`,
   `.venv/bin/legacy-extractor planificar clientes/<c>/salida [--cliente clientes/<c>/config]` y
   `.venv/bin/legacy-extractor generar clientes/<c>/salida <MÓDULO|FORM> --destino react --destino-dir clientes/<c>/react`.
   Deja `<MÓDULO>/generado/` (`TRAZABILIDAD_<FORM>.md` prellenada, `TAREAS_IA.json`, `manifiesto_generado.json`), el
   código en `aplicacion/` y los puntos de extensión `api/src/<mod>/manual/<form>/reglas.ts` y
   `web/src/features/<mod>/manual/<form>/reglas.ts` (ganchos en `context.md` §6, «Ganchos de manual/»). Lo que está
   dentro de `generado/` **nunca se edita** a mano: se reescribe en cada ejecución.
4. **Resolver solo las tareas:** cada entrada de `<MÓDULO>/generado/TAREAS_IA.json` (código, ítems, tablas, rutinas,
   built-ins) se resuelve en `manual/<form>/reglas.ts` (api o web) siguiendo `equivalencias.md` y los patrones de
   `react/referencia/`; PL/SQL nuevo, solo si hace falta, en `<MÓDULO>/sql/` compilado sin errores en `lx-oracle`.
   Por cada id resuelto, una fila en `<MÓDULO>/TRAZABILIDAD_<FORM>.md` (a mano; misma tabla que la generada) con
   estado `migrado`, `no migrado: <razón>` o `pendiente-humano: <razón>`. Roles de BD → `@Roles('<ROL>')`, solo si
   el modelo o la BD lo muestran. Errores ORA-20xxx: título en `BUSINESS_ERRORS` (`web/src/lib/api.ts`). Un patrón
   que el generador no tiene se anota en `clientes/<c>/react/PATRONES_NUEVOS.md`.
   Una tarea con `paquete` no se reimplementa: se llama a `<nombre>.<procedimiento>` con los ítems según
   `parametros` (modo IN/OUT/IN OUT); ORA-20000 se muestra como error con su texto. El paquete ya está en
   `<MÓDULO>/sql/` (`LX_<FORM>.pks/.pkb`, copiado por `generar`). Fila de trazabilidad: `<id>` → la llamada.
   Una tarea con `paquete.privada` (unidad privada del paquete) no lleva llamada: fila `migrado` → el paquete.
   El paquete hay que instalarlo en el esquema de la BD de la app antes de conectar la llamada (SQLcl como
   dueño del esquema: `@<MÓDULO>/sql/LX_<FORM>.pks` y `.pkb`, sin errores en `user_errors`); `react.sh` no lo instala.
   Si el procedimiento falla (ORA-20000 u otro), sus parámetros no vuelven: los ítems que el original había
   cambiado antes del RAISE quedan como estaban (Forms los conservaba); anotarlo en la fila si importa.
5. **Volver a generar** hasta `0 tareas`: `generar` copia las filas a mano en `generado/TRAZABILIDAD_<FORM>.md` y
   las quita de `TAREAS_IA.json`. En `api/` y `web/`: `npm run build && npm test` en verde (Jest de cada regla de
   `manual/`).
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
8. **Cierre:** `cobertura clientes/<c>/salida/modelo/formulario/<FORM>.json <MÓDULO>/generado/TRAZABILIDAD_<FORM>.md`
   en `Faltan (0)` y `Sobran (0)`; `PENDIENTES.md`, `MEJORAS_SEGURIDAD.md` y
   `PATRONES_NUEVOS.md` al día. Resumen al usuario: qué quedó migrado y probado, qué quedó pendiente y por qué.

## Límites

- Fuera de `clientes/<cliente>/react/` solo lees; no modificas el extractor, `react/`, `sombra/` ni otros
  clientes.
- Solo la BD local (`lx-oracle`) para compilar y para la sombra. En la BD del cliente, solo lo que el usuario pida
  y con el acceso que dé (paso 4 de la guía).
- Credenciales solo en `.env`; nunca en archivos del cliente ni en la salida.
- Reports (`.rdf`) no se migran con esta skill: van a `PENDIENTES.md`.
