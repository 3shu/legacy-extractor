# Trazabilidad Forms → React + NestJS — referencia ORDERS (formulario ORDERS)

Ejemplo de `react/plantillas/TRAZABILIDAD.md` lleno: ORDERS de la cafetería tal como está en `react/referencia/`.
Reexpresa `docs/REGLAS_DE_NEGOCIO.md` de formstoreact (22 triggers con lógica) con los ids de
`legacy-extractor cobertura clientes/formstoreact/salida/modelo/formulario/ORDERS.json` (68 ids, `Faltan (0)` / `Sobran (0)`).
Rutas relativas a `react/referencia/`. Sombra: escenarios de `sombra/sombra_orders.py` (S1 precios, S2 totales,
S3 alta, S4 ciclo de vida, S5 guardas).

| Id | Elemento | Destino | Sombra | Estado |
|---|---|---|---|---|
| `TRIGGER:ORDERS.WHEN-NEW-FORM-INSTANCE` | EXECUTE_QUERY al abrir | Interfaz: listado carga al entrar (`web/src/features/orders/orders-list.tsx`, `GET /api/orders`) | no aplica (interfaz) | migrado |
| `TRIGGER:ORDERS.ON-CLEAR-DETAILS` | Clear_All_Master_Details | Interfaz: la grilla de líneas se recarga al cambiar de orden (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `BLOQUE:ORDERS` | Maestro sobre ORDERS | Pantalla de detalle (`web/src/features/orders/order-detail.tsx`) + `GET/POST/PUT/DELETE /api/orders` (`api/src/orders/orders.controller.ts`) | S3 | migrado |
| `TRIGGER:ORDERS.ON-POPULATE-DETAILS` | Consulta las líneas de la orden actual | API: `GET /api/orders/:id` con `items` (`api/src/orders/orders.service.ts`) | S3 | migrado |
| `TRIGGER:ORDERS.ON-CHECK-DELETE-MASTER` | Bloquea borrar con líneas; mensaje exacto | API: `api/src/orders/rules.ts` (CannotDeleteMasterError) → 409 | no cubre (built-in MESSAGE); Jest `orders.spec.ts` | migrado |
| `TRIGGER:ORDERS.PRE-INSERT` | ORDER_ID := ORDER_SEQ.NEXTVAL | API: `api/src/orders/orders.service.ts` insertOrder | S3 | migrado |
| `TRIGGER:ORDERS.WHEN-NEW-RECORD-INSTANCE` | Limpia los totales de CTRL | Interfaz (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `ITEM:ORDERS.ORDER_ID` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3 | migrado |
| `ITEM:ORDERS.ORDER_DATA` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3 | migrado |
| `ITEM:ORDERS.CUSTOMER_ID` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3 | migrado |
| `ITEM:ORDERS.EMPLOYEE_ID` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3 | migrado |
| `ITEM:ORDERS.TOTAL_AMOUNT` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3/S4 | migrado |
| `ITEM:ORDERS.TABLE_NUMBER` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3 | migrado |
| `ITEM:ORDERS.ORDER_TYPE` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3 | migrado |
| `ITEM:ORDERS.DISCOUNT` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3 | migrado |
| `ITEM:ORDERS.FINAL_AMOUNT` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3/S4 | migrado |
| `ITEM:ORDERS.STATUES` | Columna de ORDERS | Campo del encabezado (`web/src/features/orders/order-detail.tsx`) + `OrderDto` (`api/src/orders/dto.ts`) | S3/S4 | migrado |
| `ITEM:ORDERS.NEXT_BTN` | Botón | Botón Siguiente (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:ORDERS.NEXT_BTN.WHEN-BUTTON-PRESSED` | NEXT_RECORD | Interfaz: Botón Siguiente | no cubre (built-in NEXT_RECORD) | migrado |
| `ITEM:ORDERS.PRE_BTN` | Botón | Botón Anterior (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:ORDERS.PRE_BTN.WHEN-BUTTON-PRESSED` | PREVIOUS_RECORD | Interfaz: Botón Anterior | no cubre (built-in PREVIOUS_RECORD) | migrado |
| `ITEM:ORDERS.PUSH_BUTTON8` | Botón | Botón Nueva orden (`/ordenes/nueva`) (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:ORDERS.PUSH_BUTTON8.WHEN-BUTTON-PRESSED` | CREATE_RECORD | Interfaz: Botón Nueva orden (`/ordenes/nueva`) | no cubre (built-in CREATE_RECORD) | migrado |
| `ITEM:ORDERS.PUSH_BUTTON9` | Botón | Botón Eliminar → `DELETE /api/orders/:id` (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:ORDERS.PUSH_BUTTON9.WHEN-BUTTON-PRESSED` | DELETE_RECORD + COMMIT_FORM | Interfaz: Botón Eliminar → `DELETE /api/orders/:id` | no cubre (built-in DELETE_RECORD) | migrado |
| `ITEM:ORDERS.PUSH_BUTTON10` | Botón | Botón Guardar → `POST /api/orders/commit` (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:ORDERS.PUSH_BUTTON10.WHEN-BUTTON-PRESSED` | COMMIT_FORM + mensaje | Interfaz: Botón Guardar → `POST /api/orders/commit` | S3 (guardado); mensaje: no cubre (built-in MESSAGE) | migrado |
| `ITEM:ORDERS.PUSH_BUTTON14` | Botón | Volver al listado sin guardar (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:ORDERS.PUSH_BUTTON14.WHEN-BUTTON-PRESSED` | EXIT_FORM(NO_VALIDATE) | Interfaz: Volver al listado sin guardar | no cubre (built-in EXIT_FORM) | migrado |
| `ITEM:ORDERS.ITEM15` | Botón | Botón Primero (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:ORDERS.ITEM15.WHEN-BUTTON-PRESSED` | FIRST_RECORD | Interfaz: Botón Primero | no cubre (built-in FIRST_RECORD) | migrado |
| `ITEM:ORDERS.ITEM16` | Botón | Botón Último (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:ORDERS.ITEM16.WHEN-BUTTON-PRESSED` | LAST_RECORD | Interfaz: Botón Último | no cubre (built-in LAST_RECORD) | migrado |
| `BLOQUE:ORDER_ITEMS` | Detalle sobre ORDER_ITEMS | Grilla editable de líneas (`web/src/features/orders/order-detail.tsx`) + `/api/orders/:id/items` | S3, S5 | migrado |
| `TRIGGER:ORDER_ITEMS.PRE-INSERT` | ITEM_ID := ITEM_SEQ.NEXTVAL | API: `api/src/orders/orders.service.ts` insertItem | S3 | migrado |
| `ITEM:ORDER_ITEMS.ITEM_ID` | Columna de ORDER_ITEMS | Columna de la grilla (`web/src/features/orders/order-detail.tsx`) + `OrderItemDto` | S3 | migrado |
| `ITEM:ORDER_ITEMS.ORDER_ID_FK` | Columna de ORDER_ITEMS | Columna de la grilla (`web/src/features/orders/order-detail.tsx`) + `OrderItemDto` | S3 | migrado |
| `ITEM:ORDER_ITEMS.PRODUCT_ID_FK` | Columna de ORDER_ITEMS | Columna de la grilla (`web/src/features/orders/order-detail.tsx`) + `OrderItemDto` | S3 | migrado |
| `TRIGGER:ORDER_ITEMS.PRODUCT_ID_FK.WHEN-VALIDATE-ITEM` | UNIT_PRICE := pkg_pricing.line_unit_price; TOTAL_PRICE | PL/SQL vía `GET /api/orders/price/:id` (`api/src/orders/orders.service.ts`) + total en `api/src/orders/rules.ts` | S1, S3 | migrado |
| `ITEM:ORDER_ITEMS.QUANTITY` | Columna de ORDER_ITEMS | Columna de la grilla (`web/src/features/orders/order-detail.tsx`) + `OrderItemDto` | S3 | migrado |
| `TRIGGER:ORDER_ITEMS.QUANTITY.WHEN-VALIDATE-ITEM` | TOTAL_PRICE := nvl(Q,0)*nvl(P,0) | API `api/src/orders/rules.ts` lineTotal (fuente de verdad) + web `lib/api.ts` lineTotal | S3 | migrado |
| `ITEM:ORDER_ITEMS.UNIT_PRICE` | Columna de ORDER_ITEMS | Columna de la grilla (`web/src/features/orders/order-detail.tsx`) + `OrderItemDto` | S3 | migrado |
| `ITEM:ORDER_ITEMS.TOTAL_PRICE` | Columna de ORDER_ITEMS | Columna de la grilla (`web/src/features/orders/order-detail.tsx`) + `OrderItemDto` | S3 | migrado |
| `BLOQUE:CTRL` | Bloque de control (totales y botones) | Estado local del componente (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `ITEM:CTRL.CANCEL_REASON` | Ítem de control | Estado local (`web/src/features/orders/order-detail.tsx`) | S4/S5 | migrado |
| `ITEM:CTRL.PAY_METHOD` | Ítem de control | Estado local (`web/src/features/orders/order-detail.tsx`) | S4/S5 | migrado |
| `ITEM:CTRL.SUBTOTAL` | Ítem de control | Estado local (`web/src/features/orders/order-detail.tsx`) | S2 | migrado |
| `ITEM:CTRL.DISCOUNT_AMT` | Ítem de control | Estado local (`web/src/features/orders/order-detail.tsx`) | S2 | migrado |
| `ITEM:CTRL.GST_AMT` | Ítem de control | Estado local (`web/src/features/orders/order-detail.tsx`) | S2 | migrado |
| `ITEM:CTRL.QST_AMT` | Ítem de control | Estado local (`web/src/features/orders/order-detail.tsx`) | S2 | migrado |
| `ITEM:CTRL.TOTAL_DUE` | Ítem de control | Estado local (`web/src/features/orders/order-detail.tsx`) | S2 | migrado |
| `ITEM:CTRL.TOTALS_BTN` | Botón | Botón (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:CTRL.TOTALS_BTN.WHEN-BUTTON-PRESSED` | pkg_pricing.order_totals | PL/SQL vía `GET /api/orders/:id/totals` | S2; mensaje: no cubre (built-in MESSAGE) | migrado |
| `ITEM:CTRL.CONFIRM_BTN` | Botón | Botón (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:CTRL.CONFIRM_BTN.WHEN-BUTTON-PRESSED` | pkg_orders.set_status Confirmed | PL/SQL vía `POST /api/orders/:id/status` (`@Roles('LX_VENTAS')` de demostración) | S4; mensaje: no cubre (built-in MESSAGE) | migrado |
| `ITEM:CTRL.READY_BTN` | Botón | Botón (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:CTRL.READY_BTN.WHEN-BUTTON-PRESSED` | pkg_orders.set_status Ready | PL/SQL vía `POST /api/orders/:id/status` (`@Roles('LX_VENTAS')` de demostración) | S4; mensaje: no cubre (built-in MESSAGE) | migrado |
| `ITEM:CTRL.PAY_BTN` | Botón | Botón (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:CTRL.PAY_BTN.WHEN-BUTTON-PRESSED` | set_status Paid, NVL(PAY_METHOD,'Cash') | PL/SQL vía `POST /api/orders/:id/status` (`@Roles('LX_VENTAS')` de demostración) | S4; mensaje: no cubre (built-in MESSAGE) | migrado |
| `ITEM:CTRL.CANCEL_BTN` | Botón | Botón (`web/src/features/orders/order-detail.tsx`) | no aplica (interfaz) | migrado |
| `TRIGGER:CTRL.CANCEL_BTN.WHEN-BUTTON-PRESSED` | set_status Cancelled + motivo | PL/SQL vía `POST /api/orders/:id/status` (`@Roles('LX_VENTAS')` de demostración) | S5 (20003); mensaje: no cubre (built-in MESSAGE) | migrado |
| `UNIDAD:REFRESH_ORDER_HEADER` | Relee el encabezado tras cambiar el estado | Interfaz: recarga la orden tras cada acción (`web/src/features/orders/order-detail.tsx`) | no cubre (built-in GET_BLOCK_PROPERTY) | migrado |
| `UNIDAD:CHECK_PACKAGE_FAILURE` | RAISE Form_Trigger_Failure si NOT Form_Success | Sin equivalente: los errores de la API ya cortan el flujo | no cubre (built-in FORM_SUCCESS) | migrado |
| `UNIDAD:QUERY_MASTER_DETAILS` | Consulta del detalle (código de relación generado por Forms) | API `GET /api/orders/:id` con `items` | S3 | migrado |
| `UNIDAD:CLEAR_ALL_MASTER_DETAILS` | Limpia el detalle (código de relación generado por Forms) | Interfaz: recarga de la grilla | no aplica (interfaz) | migrado |
| `RELACION:ORDERS_ORDER_ITEMS` | Maestro-detalle | Detalle + líneas en la misma pantalla; guardado conjunto `POST /api/orders/commit` (`api/src/orders/orders.service.ts`) | S3 | migrado |
| `LOV:LOV15` | LOV de productos (PRODUCT_ID, NAME, PRICE) | Sin LOV: el producto se escribe por ID; el precio sale de `pkg_pricing` (WHEN-VALIDATE-ITEM) | no aplica (interfaz) | pendiente |
| `GRUPO_REGISTROS:LOV15` | SELECT PRODUCT_ID, NAME, PRICE FROM PRODUCTS | Ídem LOV15 | no aplica (interfaz) | pendiente |

Reglas que ya viven en la BD (sin id en el formulario; se heredan al escribir en las tablas o llamar a los paquetes):
`trg_items_stock` (20001, S5), `trg_items_status_guard` (20004, S4), `pkg_orders.set_status` (20002/20003/20006, S4/S5),
`pkg_pricing.line_unit_price` (20005, S1), `pkg_pricing.order_totals` (S2).
