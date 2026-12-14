# Equivalencias Oracle Forms → React + NestJS

Cada fila con su ejemplo real en `react/referencia/` (rutas relativas a esta carpeta). Lo que no tiene ejemplo
verificado queda `SUPUESTO:`; quien lo resuelva en un cliente lo anota en su `PATRONES_NUEVOS.md` y una persona lo
promueve aquí después de verificarlo.

| Forms | React + NestJS | Ejemplo en `referencia/` |
|---|---|---|
| Bloque sobre tabla, 1 registro | Listado + modal (convenciones) con `GET/POST/PUT/DELETE /api/<mod>/<form>` | `components/listado-registros.tsx`; cliente formstoreact `categories-form.tsx`; API como `api/src/orders/orders.controller.ts` |
| Bloque multirregistro | Tabla TanStack (`components/data-table`) con filtros/orden/paginación en la URL | `web/src/features/orders/orders-list.tsx` |
| Maestro-detalle (relación) | Detalle + líneas en la misma pantalla; guardado conjunto en `POST .../commit` (una transacción) | `order-detail.tsx`, `api/src/orders/orders.service.ts` (`commit`) |
| Bloque de control | Estado local del componente | `order-detail.tsx` (totales y botones de CTRL) |
| Ítem texto/lista/casilla/radio | Componentes shadcn/ui; valores de `elementos_lista` del modelo | `order-detail.tsx` (`Select` de tipo de orden) |
| Obligatorio, longitud, máscara | DTO con class-validator (API) + validación del formulario (web) | `api/src/orders/dto.ts` |
| LOV / grupo de registros | `GET /api/<mod>/<form>/lov/<nombre>` + selector | SUPUESTO: ORDERS no la migró (LOV15 `pendiente`, el producto se escribe por ID) |
| `WHEN-VALIDATE-*` que llama a la BD | La web llama a la API, que invoca el paquete; error 409 `{code,message}` | `GET /api/orders/price/:id` → `pkg_pricing.line_unit_price` |
| `PRE-INSERT/UPDATE/DELETE`, `ON-*` | Service: invoca el paquete o reimplementa en `rules.ts` con `// Origen:` solo si era lógica del `.fmb` | `orders.service.ts` (`insertOrder`: `ORDER_SEQ`), `api/src/orders/rules.ts` |
| Triggers de BD | Nada: se disparan solos al escribir | `trg_items_stock`, `trg_items_status_guard` (sombra S4/S5) |
| `POST-QUERY` | Columna calculada en la consulta del service | SUPUESTO: ORDERS no tiene `POST-QUERY` |
| `WHEN-BUTTON-PRESSED` | Botón + llamada a la API | botones de estado en `order-detail.tsx` → `POST /api/orders/:id/status` |
| `COMMIT_FORM`, cambios pendientes | Estado "sucio" en React; guardado explícito; navegación entre registros bloqueada con cambios | `order-detail.tsx` (`dirty`) |
| Errores de restricción (FRM-40508/40509/40510 + ORA-00001/01400/02291/02292/12899) | 409 `{code, message}` por el filtro de la plantilla; la web muestra `ORA-0000n` y el mensaje de Oracle | `react/plantillas/aplicacion/api/src/oracle-error.filter.ts`; piloto CATEGORIES_FORM |
| Formulario de un registro con botones first/PRE/Next/last | Listado + modal: la paginación del listado reemplaza los botones; FRM-40352/40100 no aparecen | `react/plantillas/aplicacion/web/src/components/listado-registros.tsx`; piloto CATEGORIES_FORM |
| `MESSAGE` / ORA-20xxx | Toast; errores localizados por código mostrando el mensaje original | `web/src/lib/api.ts` (`describeError`), `api/src/orders/oracle-error.filter.ts` |
| Alertas (SHOW_ALERT, ALERTA, FR_SHOW_ALERTA) | Ventana modal con Aceptar: `alerta('texto')` en `validar`/`validarItem`/`sinFilas`; `aviso_` y 409 de `manual/` | `web/src/generado/pantalla-generada.tsx` (`AlertasForms`) |
| `CALL_FORM` / `OPEN_FORM` / `NEW_FORM` | Navegación de TanStack Router (ruta o modal) con parámetros de búsqueda | SUPUESTO (se verifica en el piloto MAIN_MENU) |
| `:GLOBAL.*`, `:PARAMETER.*` | Contexto de React / parámetros de ruta; en la API, la sesión | SUPUESTO |
| Unidades de programa / `.pll` | Si son de BD: se invocan. Si son de cliente: `rules.ts` o paquete nuevo `<MOD>_<FORM>_PKG` | `rules.ts` (`lineTotal`, `payMethodOrDefault`) |
| Menú (`.mmb`) / formulario menú | Menú lateral: solo sus opciones, etiqueta tal cual y en su orden, sin grupos `MOD_*` (convenciones: Menú lateral) + `@Roles` por rol de BD | `clientes/formstoreact/react/aplicacion/web/src/components/layout/data/sidebar-data.ts` |
| Rol de BD que habilita una acción | `@Roles('<ROL>')` en el controller (403 sin el rol) | `orders.controller.ts` (`setStatus`, demostración) |
| `USER` en PL/SQL | Igual que en Forms: la conexión es del usuario de la sesión | `api/src/oracle.service.ts` |
| Pantalla de conexión (LOGON) | `/login` con usuario y contraseña de la BD | `web/src/routes/login.tsx`, `api/src/auth/` |
| Bloqueo de registro, modo consulta con comodines, foco retenido por `WHEN-VALIDATE-ITEM`, teclas de función, pila de `CALL_FORM` | Sin equivalente fiel → `PENDIENTES.md` con razón | `docs/LIMITACIONES.md` de formstoreact |
| Navegación `FIRST/NEXT/PREVIOUS/LAST_RECORD` | Paginación estándar del listado (convenciones: Listado + modal), no botones propios | `components/listado-registros.tsx` (la referencia ORDERS todavía usa botones: no copiar ese patrón) |
| `EXIT_FORM(NO_VALIDATE)` | Volver al listado sin guardar | `order-detail.tsx` |

## Modo sombra

| Qué cubre | Cómo | Ejemplo |
|---|---|---|
| Función/paquete de la BD | `s.plsql("BEGIN :r := pkg.f(:p); END;", {"r": oracledb.NUMBER, ...})` frente a `s.api(...)` | `sombra/sombra_orders.py` S1, S2 |
| Alta con triggers de BD | DML del SAVE del formulario frente a `POST .../commit`; luego `s.consulta` del estado | S3 |
| Error de negocio | `s.codigo_error(...)` == `code` del 409 de la API | S5 |
| Código del trigger del `.fmb` | `bind_items(codigo)` (solo `:B.I` → bind); built-ins → `no cubre` | `react/plantillas/sombra_PLANTILLA.py` |
