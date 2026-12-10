# Convenciones de la migración a React + NestJS

Valores por defecto; se pueden cambiar por cliente y el cambio se anota al final de la copia del cliente
(`clientes/<c>/react/convenciones.md`).

| Qué | Convención | Ejemplo |
|---|---|---|
| Aplicaciones | **Una** por cliente: `clientes/<c>/react/aplicacion/{api,web}` (nace de `react/plantillas/aplicacion/`) | — |
| Marcadores de la plantilla | `LX-PLANTILLA` → alias (minúsculas con guiones), `LX Plantilla` → nombre visible, `lx-plantilla` → prefijo npm | `cafeteria`, `Cafetería`, `cafeteria-api` |
| Variables | `aplicacion/.env` (de `.env.example`): `LX_REACT_DB_DSN`, `LX_REACT_API_PORT` (3100), `LX_REACT_WEB_PORT` (5273), `LX_REACT_SESION_MINUTOS`, `VITE_API_URL` | — |
| Módulo NestJS | Uno por formulario en `api/src/<mod>/<form>/` (`<form>.controller.ts`, `<form>.service.ts`, `dto.ts`, `rules.ts` solo si hay reglas del `.fmb`); se registra en `api/src/main.ts` | — |
| Rutas de la API | `/api/<mod>/<form>[/...]` en minúsculas con guiones | `/api/ventas/ordenes` |
| Pantallas | `web/src/features/<mod>/<form>/` y rutas `web/src/routes/_app/<mod>/<form>...` | `/_app/ventas/ordenes/$id` |
| Menú lateral | Solo las opciones del menú de Forms (`.mmb` o formulario menú), con su etiqueta tal cual y en su orden, en un grupo sin título (`web/src/components/layout/data/sidebar-data.ts`). **Nunca** nombres de módulo del análisis (`MOD_*`) ni grupos inventados; los módulos solo organizan carpetas y rutas | `Customers`, `Categories` |
| Interfaz tal cual | Etiquetas, prompts, títulos y textos de botones y del menú se copian del modelo/XML **sin traducir ni renombrar** (en el idioma del Forms de referencia). Si el Forms que se ejecuta para comparar difiere del `.fmb` analizado (p. ej. una copia traducida), mandan los textos del que se ejecuta y la diferencia se anota en "Cambios por cliente". Título de pantalla: el de la ventana; si es genérico (`MODULE1`, `WINDOW1`), la etiqueta de la opción del menú que abre el formulario | `Categories` (MAIN_MENU.ITEM12) |
| Listado + modal | Todo bloque sobre tabla de un registro (`registros_mostrados` = 1) se migra como **listado** `ListadoRegistros` (`components/listado-registros.tsx`: tabla TanStack + `DataTablePagination`, Rows per page, Page N of M) y un **modal** (`components/ui/dialog.tsx`) donde se dan de alta, cambian y borran los registros; clic en la fila abre el modal. El botón de alta del Forms abre el modal vacío; EXIT queda en el listado. Nunca los botones de navegación del Forms (first/PRE/Next/last) | `CATEGORIES_FORM` (`categories-form.tsx`) |

| Paquete de lógica nueva | `<MOD>_<FORM>_PKG` en `clientes/<c>/react/<MÓDULO>/sql/`, solo si hace falta. Con módulos automáticos (`MOD_<FORM>`) se usa `<FORM>_PKG` para no repetir el nombre | `CATEGORIES_FORM_PKG` |
| SQL de la API | **Sin calificar** (`ORDERS`, `pkg_x`), resuelto por sinónimos/grants como en Forms | — |
| Origen de cada regla | `// Origen: <id de la trazabilidad>` en TypeScript; `-- Origen: <id>` en PL/SQL (varios ids separados por comas; `verificar` los busca) | `// Origen: TRIGGER:ORDERS.PRE-INSERT` |
| Errores de negocio | ORA-20000..20999 → 409 `{code, message}`; título en español en `BUSINESS_ERRORS` (`web/src/lib/api.ts`) | — |
| Sombra | `clientes/<c>/react/<MÓDULO>/sombra/sombra_<form>.py` (de `react/plantillas/sombra_PLANTILLA.py`) → `RESULTADOS_SOMBRA_<FORM>.md` | — |
| Esquema | El dueño de las tablas; la API entra como cada usuario y llega por sinónimos. Varios esquemas: se decide por cliente y se anota aquí | — |

## Cambios por cliente

(ninguno en la referencia)
