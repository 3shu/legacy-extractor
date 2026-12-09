# Equivalencias Forms → APEX 26.2

Cada fila dice a qué se lleva un elemento del modelo canónico y dónde hay un ejemplo **real** en APEXlang
(`apex/referencia/apexlang/lx-referencia/`, ver `apex/referencia/LEEME.md`). Lo que todavía no tiene ejemplo
importado y probado se marca `SUPUESTO:`; se confirma en el piloto y se actualiza aquí.

Principios (de formstoreact): la BD es la fuente de verdad (los paquetes existentes se **invocan**, no se
reescriben); fase 1 = **replicar, no mejorar**; cada regla lleva su origen (`comments { comments: Origen: ... }`).

| Forms (modelo) | APEX / BD | Ejemplo APEXlang | Notas |
|---|---|---|---|
| Bloque sobre tabla, 1 registro | Listado + modal (convenciones): Interactive Report + página modal con región `type: form` y procesos `formInitialization` / `formAutoRowProcessing` / `closeDialog` | `pages/p00002-categorias.apx` + `pages/p00003-category.apx`; cliente formstoreact páginas 1000/1001 | Botones con `databaseAction: insert/update/delete` |
| Bloque sobre tabla, varios registros (`registros_mostrados` > 1) | Interactive Grid editable | `pages/p00004-productos.apx` | |
| Relación maestro-detalle | IG maestro + IG detalle (o formulario + IG) | `pages/p00005-ordenes.apx` | Columnas de enlace de la `relacion` del modelo |
| Bloque de control (sin tabla) | Ítems de página sin origen en región `staticContent` | `pages/p00006-cambiar-estado.apx` | |
| Ítem texto / lista / casilla / radio | `textField` / `selectList` / `checkbox` / `radioGroup` | `p00006` (`textField`, `selectList` con `lov { type: staticValues }`) | Valores de `elementos_lista`. SUPUESTO: `checkbox`, `radioGroup` (sin ejemplo) |
| Ítem obligatorio, longitud | `validation { valueRequired: true maxLength: n }` | `p00003` | SUPUESTO: máscara (`formatMask`) sin ejemplo |
| Ítem de solo lectura / calculado al mostrar | `displayOnly` + proceso `beforeHeader` | `p00006` (`P6_ESTADO_ACTUAL`, `process cargar-estado`) | |
| Valor inicial | Default del ítem | — | SUPUESTO: `$$DATE$$` → `sysdate`; `:GLOBAL.X` → Application Item |
| LOV + grupo de registros | LOV compartida SQL con columna de retorno | `shared-components/lovs/categories-category-name.apx`; uso en `p00004` | `lov { type: sharedComponent lov: @<lov> }` |
| `WHEN-VALIDATE-ITEM` / `-RECORD` | Validación `functionBodyReturningBoolean` que llama al paquete | `p00006`, `validation transicion-permitida` | **`functionBody` = devuelve texto de error**, no booleano |
| `PRE-INSERT/UPDATE/DELETE`, `ON-*` | Proceso `executeCode` que invoca el paquete | `p00006`, `process aplicar-estado` | Trigger de BD solo si ya era regla de datos |
| `POST-QUERY` (campos calculados) | Columna calculada en la consulta o vista; o proceso `beforeHeader` en un formulario | `p00006` | |
| `WHEN-BUTTON-PRESSED` | Botón + proceso (`whenButtonPressed: @boton`) o Dynamic Action | `p00006` | Según vaya o no al servidor |
| `WHEN-LIST-CHANGED`, `SET_ITEM_PROPERTY(VISIBLE)` | Dynamic Action `show` / `hide` con `clientSideCondition` | `p00006`, `dynamicAction mostrar-motivo` | `hide` con `fireWhenEventResultIs: false` |
| `WHEN-NEW-*-INSTANCE`, `KEY-*` | Dynamic Action o se descarta | — | Navegación propia de Forms sin equivalente → `PENDIENTES.md` con razón |
| Alerta / `MESSAGE` | Mensaje de error de la validación, `successMessage`, `requiresConfirmation` | `p00006` (`error`, `successMessage`), `p00003` (botón delete) | SUPUESTO: `apex_error` en paquetes |
| `CALL_FORM` con parámetros | Enlace a página modal con ítems | `p00001` (columna `ORDER_ID` tipo `link` → página 6, `P6_ORDER_ID`), `p00002` | Refresco al cerrar: `dynamicAction` con `event: apexafterclosedialog` |
| `OPEN_FORM` / `NEW_FORM` | Enlace o redirección a página normal | — | SUPUESTO |
| Unidades de programa / `.pll` | Paquete `<MOD>_<FORM>_PKG` en BD | — | Built-ins de Forms se reemplazan o se marcan en `PENDIENTES.md` |
| Menú (`.mmb`) | Navigation Menu (`shared-components/lists/navigation-menu.apx`) + autorizaciones | `navigation-menu.apx` | Solo las opciones del menú de Forms, etiqueta tal cual y en su orden; sin `MOD_*` (convenciones) |
| `FIRST/NEXT/PREVIOUS/LAST_RECORD`, botones first/PRE/Next/last | Paginación estándar del Interactive Report (convenciones: Listado + modal); no se crean botones propios | `p00002-categorias.apx` | La región `form` no tiene paginación (verificado en el metadata 26.2) |
| Rol de menú / rol de BD | Autorización `plSqlFunctionBody` que consulta `DBA_ROLE_PRIVS` con `:APP_USER` | `shared-components/authorizations.apx` (`rol-lx-ventas`), aplicada en `p00006` | Requiere `GRANT SELECT ON SYS.DBA_ROLE_PRIVS` al esquema de análisis (`seguridad.md`) |
| Usuarios de BD (`DEFAULT USER`) | Autenticación "Database Accounts" | `shared-components/authentications.apx` | Decisión del usuario |
| `:GLOBAL.*`, `:PARAMETER.*` | Application Items / ítems de página | — | SUPUESTO |
| `USER` en PL/SQL | `:APP_USER` / `SYS_CONTEXT('APEX$SESSION','APP_USER')` | — | En APEX `USER` devuelve el esquema de análisis: riesgo `sesion_bd`, revisar uno a uno |

## Reglas de escritura APEXlang (verificadas)

- Sin comentarios `--`: el origen va en `comments { comments: ... }`.
- Procesos nuevos: `advanced { executionMappingIdentifier: <número único> }`.
- Dynamic actions: `selectionType: items` + `items: P_X` en `when` y `affectedElements`; `item:` en `clientSideCondition`.
- Reporte clásico: `componentAppearance { template: @/standard }` además de `appearance`.
- Valores válidos de cualquier propiedad: `apexlang_meta_data.json` (ruta en `apex/referencia/LEEME.md`).
