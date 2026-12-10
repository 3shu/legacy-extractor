# Aplicación de referencia APEXlang (app 900, `LX Referencia`)

Ejemplos reales de APEXlang 26.2 que la skill `migrar-apex` copia y adapta. Todo lo que hay en `apexlang/` es la
**exportación de APEX** (`apex export -applicationid 900 -exptype APEXLANG`), no texto escrito a mano: lo escrito a
mano se validó, se importó y se volvió a exportar. Importar y volver a exportar da archivos idénticos (verificado
2026-12-05).

Workspace `LX_MIGRA`, esquema de análisis `APP_DATA`, alias `LX-REFERENCIA`. Se abre en
`http://localhost:8080/ords/r/lx_migra/lx-referencia/home` con una cuenta de BD (p. ej. `APP_DATA`).

## Patrón → dónde está

Rutas relativas a `apexlang/lx-referencia/`.

| Patrón (spec §7) | Origen en Forms | Archivo y componente |
|---|---|---|
| Formulario de un registro (modal, con parámetro) | Bloque de un registro | `pages/p00003-category.apx` (región `type: form`, procesos `formInitialization` + `formAutoRowProcessing`, botones con `databaseAction`) |
| Reporte con enlace a la modal | Bloque de consulta + `CALL_FORM` | `pages/p00002-categorias.apx` (`link { target: { page: 3 items: { P3_CATEGORY_ID: \#CATEGORY_ID#\ } } }`) |
| Interactive Grid editable | Bloque multirregistro | `pages/p00004-productos.apx` |
| LOV compartida con retorno | LOV + grupo de registros | `shared-components/lovs/categories-category-name.apx`; uso en la columna `CATEGORY_ID_FK` de `p00004` (`lov { type: sharedComponent lov: @categories-category-name }`) |
| Maestro-detalle (IG + IG) | Relación entre bloques | `pages/p00005-ordenes.apx` (ORDERS → ORDER_ITEMS) |
| Validación PL/SQL que llama al paquete | `WHEN-VALIDATE-ITEM` | `pages/p00006-cambiar-estado.apx`, `validation transicion-permitida` (`pkg_orders.can_transition`) |
| Proceso que invoca el paquete | `PRE-UPDATE` / `WHEN-BUTTON-PRESSED` | `p00006`, `process aplicar-estado` (`pkg_orders.set_status`) |
| Carga de datos antes de mostrar | `POST-QUERY` / `WHEN-NEW-FORM-INSTANCE` | `p00006`, `process cargar-estado` (`point: beforeHeader`) |
| Dynamic Action mostrar/ocultar | `WHEN-LIST-CHANGED` + `SET_ITEM_PROPERTY(VISIBLE)` | `p00006`, `dynamicAction mostrar-motivo` (acciones `show` / `hide` con `fireWhenEventResultIs: false`) |
| Página modal con parámetros | `CALL_FORM` con parámetros | `p00006` (`P6_ORDER_ID`, protegido con checksum) abierta desde `pages/p00001-home.apx`, región `ordenes-abiertas`, columna `ORDER_ID` tipo `link` |
| Refrescar al cerrar la modal | — | `p00001`, `dynamicAction refrescar-al-cerrar` (`event: apexafterclosedialog`) |
| Menú de navegación | Menú `.mmb` | `shared-components/lists/navigation-menu.apx` |
| Autorización por rol de BD | Roles de menú / roles de BD | `shared-components/authorizations.apx`, `rol-lx-ventas` (consulta `DBA_ROLE_PRIVS` con `:APP_USER`); aplicada en `p00006` (`security { authorizationScheme: @rol-lx-ventas }`) |
| Autenticación "Database Accounts" | Usuarios de BD | `shared-components/authentications.apx` |
| Origen de cada regla | — | propiedad `comments { comments: Origen ... }` (APEXlang **no admite** comentarios `--`) |

## Verificado en el navegador (2026-12-05)

Entrada con `APP_DATA`; reporte de órdenes abiertas; la modal de la orden 3 se abre con el estado cargado; al elegir
`Cancelled` aparece el motivo; `Open → Paid` lo rechaza la validación ("Transición de estado no permitida.");
`Open → Confirmed` lo aplica `pkg_orders.set_status` (la orden 3 quedó `Confirmed` y el total recalculado de 48 a
55.2 en la BD local). **No verificado:** que un usuario sin `LX_VENTAS` reciba la denegación.

## Cosas que se aprendieron (las usa la guía)

- **Esquema del lenguaje:** `sqlcl/lib/ext/apexlang-compiler.jar` → `mmd/26.2.0-11+3480/apexlang.zip` →
  `apexlangmeta/apexlang_meta_data.json`. Para cada tipo de componente (`componentTypes`) da las propiedades
  (`groupName.propertyName`) y, en `properties[id].lov.values[].name`, los valores válidos en APEXlang.
- En validaciones, `type: functionBody` es "función que **devuelve el texto del error**"; la que devuelve booleano es
  `functionBodyReturningBoolean` (con `error { errorMessage: ... }`).
- Selección de ítems en dynamic actions: `selectionType: items` + `items: P6_X`; en `clientSideCondition` es `item:`.
- `successMessage { successMessage: ... }` (grupo y propiedad con el mismo nombre).
- Procesos nuevos: cada uno necesita `advanced { executionMappingIdentifier: <número único> }`; sin él,
  `apex validate` da `DUPLICATED_COMPONENT`.
- Reportes clásicos: además de `appearance { template }` exigen `componentAppearance { template: @/standard }`.
- La exportación ordena los componentes alfabéticamente y normaliza el formato; no pierde nada.
- **Una app nueva nace de archivos:** `apex/plantillas/aplicacion/` (esqueleto sacado de esta app: login, inicio,
  menú, autenticación, tema) con `apex validate` + `apex import` crea la aplicación sin el App Builder (verificado
  2026-12-05: app 990 `LX Plantilla` importada en `LX_MIGRA`, su login responde en
  `/ords/r/lx_migra/lx-plantilla/login`). El `id` sale de `deployments/default.json`; sin `checksumSalt`, APEX
  genera uno al importar.
- **Clave ROWID en una región `form`** (verificado 2026-12-10 con `apex validate` + `apex import`, generador
  `generar --destino apex`): ítem oculto con `source { formRegion: @<región> column: ROWID dataType: rowid
  primaryKey: true }`. El listado lo enlaza con `ROWIDTOCHAR(ROWID) AS LX_ROWID`.
- `apex validate -input aplicacion` funciona **sin conexión** (`sql -S /nolog`): sirve en pruebas automáticas.
- En un Interactive Report, toda columna necesita `heading` (también las `hidden`); `maxLength` solo existe en
  ítems de texto (en un `selectList` da `INVALID_PROPERTY`).
- Una página suelta **no se importa**: `apex import -input <página>.apx` no resuelve las referencias de la app
  (`REFERENCE_NOT_FOUND: @/drawer`) e intenta crear otra aplicación. Siempre se importa la carpeta de la aplicación.
- La autorización por rol necesita `GRANT SELECT ON SYS.DBA_ROLE_PRIVS TO <esquema de análisis>` (hecho en la BD
  local; con un cliente es un requisito que hay que pedir). Rol de prueba local: `LX_VENTAS`, concedido a `APP_DATA`.
- `PKG_ORDERS` maneja también el estado `Ready`, que la lista estática de `P6_NUEVO_ESTADO` no tiene: en la
  referencia da igual, pero al migrar los valores salen de la BD, no de memoria.
