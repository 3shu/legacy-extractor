# Convenciones de la migración a APEX

Valores por defecto; se pueden cambiar por cliente y el cambio se anota al final de este archivo en la copia del
cliente (`clientes/<c>/apex/convenciones.md`).

| Qué | Convención | Ejemplo |
|---|---|---|
| Navigation Menu | Solo las opciones del menú de Forms (`.mmb` o formulario menú), con su etiqueta tal cual y en su orden. **Nunca** nombres de módulo del análisis (`MOD_*`) ni entradas inventadas (salvo Inicio) | `Customers`, `Categories` |
| Interfaz tal cual | Etiquetas de ítems, títulos de región/página y textos de botones se copian del modelo/XML **sin traducir ni renombrar**. Si el Forms que se ejecuta para comparar difiere del `.fmb` analizado (p. ej. una copia traducida), mandan los textos del que se ejecuta y la diferencia se anota en "Cambios por cliente". Título de página: el de la ventana; si es genérico (`MODULE1`, `WINDOW1`), la etiqueta de la opción del menú | `Categories` |
| Listado + modal | Todo bloque sobre tabla de un registro (`registros_mostrados` = 1) se migra como **Interactive Report** (paginación `rowRangesXToYOfZ`, filas por página desde Actions, orden por la clave si el bloque no tiene ORDER BY) con enlace por fila a una **página modal** (`pageMode: modalDialog`, región `form`) donde se dan de alta, cambian y borran los registros; refresco con `apexafterclosedialog`. El botón de alta del Forms abre el modal vacío; EXIT queda en el listado. Nunca los botones de navegación del Forms (first/PRE/Next/last). La región `form` no tiene paginación (verificado en `apexlang_meta_data.json` 26.2) | `CATEGORIES_FORM`: páginas 1000 (listado) y 1001 (modal) |
| Aplicaciones | **Una** por cliente | — |
| Id de aplicación | `100` (local; en el cliente, el que asigne su APEX) | `100` |
| Alias de aplicación | Nombre corto del cliente en minúsculas con guiones | `cafeteria` |
| Fuente APEXlang | `clientes/<c>/apex/aplicacion/` (se importa siempre completa) | — |
| Páginas por módulo | Bloques de 100 por módulo; la base propuesta es 1000 + 100 × posición alfabética del módulo en `<salida>/plan/` (o la primera libre). Una vez asignados, los números no cambian: quedan en `clientes/<c>/apex/paginas_apex.json` (no borrar). `<base>+0..49`: generadas por `generar --destino apex` (pantalla k: listado `+2k`, modal `+2k+1`; un detalle solo tiene modal); `<base>+50..99`: manuales | MOD_CATEGORIES_FORM = 1000–1099 |
| Páginas comunes | 1 = inicio, 9999 = login, 0 = global | — |
| Alias de página | Generadas: `<MOD>-<FORM>-<BLOQUE>` (listado) y `<MOD>-<FORM>-<BLOQUE>-REGISTRO` (modal); manuales: `<MOD>-<FORM>-<parte>` | `MOD-ORDERS-ORDERS-ORDERS`, `MOD-ORDERS-ORDERS-ORDERS-REGISTRO` |
| Paquete de lógica | `<MOD>_<FORM>_MANUAL_PKG` (lo crea `generar` una vez con los ganchos `al_cargar`, `validar`, `antes_de_guardar`, `despues_de_guardar`; paquetes existentes del cliente se invocan, no se copian) | `MOD_ORDERS_ORDERS_MANUAL_PKG` |
| Ítems de página | `P<página>_<ITEM del modelo>` | `P1000_ORDER_ID` |
| Esquema de análisis | El dueño de las tablas (con varios esquemas se decide por cliente y se anota aquí) | `APP_DATA` |
| Workspace local | `LX_MIGRA` | — |
| Autorizaciones | `rol-<rol de BD en minúsculas>` | `rol-lx-ventas` |
| LOV compartidas | `<tabla>-<columna mostrada>` (como las nombra APEX) | `categories-category-name` |
| `executionMappingIdentifier` | `<página><nn>` (único dentro de la app) | `100001` |
| Origen de cada regla | `comments { comments: Origen: <id de la trazabilidad> }` en APEXlang; `-- Origen: <id>` en PL/SQL (varios ids separados por comas; `verificar` los busca) | `-- Origen: TRIGGER:ORDERS.PRE-INSERT` |

## Cambios por cliente

(ninguno en la plantilla)
