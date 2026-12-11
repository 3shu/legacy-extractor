---
name: migrar-apex
description: Migra un módulo (o un formulario) de un cliente de Oracle Forms a Oracle APEX 26.2 en APEXlang, con paquetes PL/SQL, trazabilidad completa y pruebas de equivalencia, a partir de la salida de legacy-extractor. Usar cuando se pida "migra el módulo X a APEX", "pasa el formulario Y a APEX" o "/migrar-apex <cliente> <MÓDULO> [<FORM>]".
---

# Migrar Forms → APEX

Argumentos: `<cliente> <MÓDULO> [<FORM>]`. Sin `<FORM>`, se migran todos los formularios del módulo en el orden
del informe. Si falta algo, pídelo y lista lo disponible (`ls clientes/<cliente>/salida/informes`).

Antes de empezar lee: `apex/GUIA_MIGRACION_APEX.md` (el flujo), `apex/referencia/equivalencias.md`,
`apex/referencia/convenciones.md`, `apex/referencia/seguridad.md` y `apex/referencia/LEEME.md` (dónde está cada
patrón APEXlang y lo aprendido del lenguaje). Entorno: `docs/guia-apex-local.md`.

## Principios (no negociables)

1. **La BD es la fuente de verdad.** Los paquetes y triggers que ya existen se invocan, no se reescriben.
2. **Fase 1 = replicar, no mejorar.** Mismo comportamiento, mensajes y reglas que el Forms. Las mejoras van a
   `MEJORAS_SEGURIDAD.md` o `PENDIENTES.md`, no al código.
3. **Origen de cada regla:** `-- Origen: <id de la trazabilidad, p. ej. TRIGGER:B01.POST-QUERY>` en PL/SQL; `comments { comments: Origen: ... }` en
   APEXlang (APEXlang no admite `--`).
4. **Nada se pierde en silencio:** todo id de `legacy-extractor cobertura` tiene fila en `generado/TRAZABILIDAD_<FORM>.md`, con
   destino o `no migrado: <razón>`.
5. **No inventar:** tablas, columnas, reglas y valores salen del modelo, del XML o de la BD. Lo no verificado se
   marca `SUPUESTO:`.
6. **Nada se da por migrado sin importarlo y abrirlo.** Autenticación: cuentas de BD.
7. **Todo se crea en archivos, nunca en el App Builder.** La aplicación, sus páginas y componentes compartidos se
   escriben en APEXlang y entran a APEX solo con `apex import`. No uses el App Builder ni sus asistentes (ni en
   Chrome ni de ningún modo) para crear o modificar nada: lo que no está en `aplicacion/` no existe. El navegador
   solo abre la aplicación ya importada para probarla (paso 6).
8. **No escribas APEXlang de memoria:** copia el patrón de `apex/referencia/apexlang/` y comprueba propiedades y
   valores en `apexlang_meta_data.json` (ruta en `apex/referencia/LEEME.md`).
9. **Interfaz tal cual y paginación estándar.** Etiquetas, títulos, botones y opciones del menú se copian del
   Forms sin traducir ni renombrar; el menú muestra solo las opciones del menú de Forms, nunca `MOD_*`. La
   navegación entre registros usa la paginación estándar, no botones propios. **Todo bloque sobre tabla de un
   registro se migra como listado paginado + formulario modal** para alta, cambio y borrado; los botones
   first/PRE/Next/last del Forms no se copian (convenciones: Menú, Interfaz tal cual, Listado + modal).

## Flujo por formulario

Salida en `clientes/<cliente>/apex/` (ver convenciones): `aplicacion/` (APEXlang de la única app),
`<MÓDULO>/generado/` (de `generar`), `<MÓDULO>/sql/`, `<MÓDULO>/TRAZABILIDAD_<FORM>.md` (a mano),
`<MÓDULO>/PRUEBAS.md`, `<MÓDULO>/PENDIENTES.md`, `MEJORAS_SEGURIDAD.md`. Plantillas en `apex/plantillas/`.

1. **Contexto:** `clientes/<c>/salida/informes/<MÓDULO>/datos_informe.json`, `migracion/manifiesto_<MOD>.json`,
   `modelo/formulario/<FORM>.json` (riesgos incluidos) y, si hace falta, el XML convertido. Columnas y
   constraints reales con SQLcl (`DBA_TAB_COLUMNS`, `DBA_CONSTRAINTS`).
2. **Aplicación (solo la primera vez por cliente):** si no existe `clientes/<c>/apex/aplicacion/`, copiar
   `apex/plantillas/aplicacion/` y reemplazar `LX-PLANTILLA` / `LX Plantilla` / `lx-plantilla` por el alias y el
   nombre del cliente (`convenciones.md`) y el `id` de `deployments/default.json` por el de la app. Así nace la app,
   sin asistente.
3. **Generar primero:** lo mecánico (listado + modal por bloque, DML por ROWID, LOV sin binds, maestro-detalle, menú)
   lo escribe el generador, no tú:
   `.venv/bin/legacy-extractor clasificar clientes/<c>/salida [--cliente clientes/<c>/config]`,
   `.venv/bin/legacy-extractor planificar clientes/<c>/salida [--cliente clientes/<c>/config]` y
   `.venv/bin/legacy-extractor generar clientes/<c>/salida <MÓDULO|FORM> --destino apex --destino-dir clientes/<c>/apex`.
   Deja las páginas en `aplicacion/pages/` (listado `<base>+2k`, modal `<base>+2k+1`), `navigation-menu.apx`, las LOV,
   `<MÓDULO>/generado/` (`TRAZABILIDAD_<FORM>.md` prellenada, `TAREAS_IA.json`, `manifiesto_generado.json`) y el
   paquete manual `<MÓDULO>/sql/<mod>_<form>_manual_pkg.sql` con sus cuatro ganchos (`al_cargar`, `validar`,
   `antes_de_guardar`, `despues_de_guardar`), que las páginas generadas llaman siempre. Lo generado (páginas
   generadas, menú, LOV y `generado/`) **nunca se edita** a mano: se reescribe en cada ejecución.
4. **Resolver solo las tareas:** cada entrada de `<MÓDULO>/generado/TAREAS_IA.json` se resuelve en el paquete
   `<mod>_<form>_manual_pkg` (ítems con `v('P<pág>_<ITEM>')` y `apex_util.set_session_state`; errores con
   `raise_application_error(-20xxx, ...)`; `-- Origen: <id>`) o, si necesita interfaz que no cabe en un gancho
   (un botón con acción propia, un ítem calculado), en una página manual `<base>+50..99` copiando el patrón de
   `apex/referencia/apexlang/`. Paquetes existentes del cliente se invocan, no se copian. Por cada id resuelto, una
   fila en `<MÓDULO>/TRAZABILIDAD_<FORM>.md` (a mano; misma tabla que la generada) con estado `migrado`,
   `no migrado: <razón>` o `pendiente-humano: <razón>`.
   Una tarea con `paquete` no se reimplementa: se llama a `<nombre>.<procedimiento>` con los ítems según
   `parametros` (modo IN/OUT/IN OUT); ORA-20000 se muestra como error con su texto. El paquete ya está en
   `<MÓDULO>/sql/` (`LX_<FORM>.pks/.pkb`, copiado por `generar`). Fila de trazabilidad: `<id>` → la llamada.
   Una tarea con `paquete.privada` (unidad privada del paquete) no lleva llamada: fila `migrado` → el paquete.
   Si el procedimiento falla (ORA-20000 u otro), sus parámetros no vuelven: los ítems que el original había
   cambiado antes del RAISE quedan como estaban (Forms los conservaba); anotarlo en la fila si importa.
   **Máximo 3 ciclos fallidos de `apex validate` por página manual**; después, salida de escape: la página se quita
   de `aplicacion/`, el `.apx` y los errores van a `PENDIENTES.md` y la fila queda `pendiente`. No se arma en el
   App Builder. `apex export` no se ejecuta sobre `aplicacion/` (lo generado es la fuente); para comparar, se
   exporta a una carpeta temporal.
5. **Volver a generar** hasta `0 tareas` (`generar` copia las filas a mano en `generado/TRAZABILIDAD_<FORM>.md` y
   las quita de `TAREAS_IA.json`) y levantar: `scripts/apex.sh subir <c>` compila `*/sql/*.sql` contra `lx-oracle`,
   valida e importa la carpeta completa (0 errores) e imprime la URL.
6. **Prueba:** abrir la página (Claude in Chrome contra ORDS) y recorrer `PRUEBAS.md` contra el mismo formulario
   en el Forms de la VM, comparando pantalla y estado de la BD. Lo que no puedas ver, pídele al usuario que lo
   confirme; no lo marques como igual por tu cuenta.
7. **Cierre:** `cobertura clientes/<c>/salida/modelo/formulario/<FORM>.json <MÓDULO>/generado/TRAZABILIDAD_<FORM>.md`
   en `Faltan (0)` y `Sobran (0)`; `PENDIENTES.md` y `MEJORAS_SEGURIDAD.md` al día.
   Resumen al usuario: qué quedó migrado y probado, qué quedó pendiente y por qué.

## Límites

- Fuera de `clientes/<cliente>/apex/` solo lees; no modificas el extractor, `apex/` ni otros clientes.
- Solo la BD local (`lx-oracle`) para compilar e importar. En la BD del cliente, solo lo que el usuario pida y
  con el acceso que dé (paso 4 de la guía).
- `USER`, roles de sesión y privilegios del usuario en el código Forms: revisar uno a uno (`seguridad.md`).
- Reports (`.rdf`) no se migran con esta skill: van a `PENDIENTES.md`.
