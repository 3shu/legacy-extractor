# Referencia React + NestJS (ORDERS de la cafetería)

Copia de `../formstoreact` (`api/`, `web/`) apuntando a `lx-oracle`, con login por cuentas de BD. Es el **ejemplo
de patrones**: la skill copia de aquí la forma de hacer cada cosa, nunca el código de ORDERS a un cliente.
Las líneas son aproximadas.

## Cómo levantarla

```bash
docker/usuarios_prueba.sh                         # una vez: LX_VENDEDOR / LX_CONSULTA (contraseñas en .env)
cd react/referencia/api && npm ci && npm run build && npm start     # http://localhost:3100 (Swagger /api/docs)
cd react/referencia/web && npm ci && npm run dev                    # http://localhost:5273
.venv/bin/python react/referencia/sombra/sombra_orders.py           # sombra: 31 comparaciones, 0 diferencias
```

Lee el `.env` de la raíz del proyecto (`LX_REACT_*`, `VITE_API_URL`, `LX_SOMBRA_*`). La app de un cliente, en
cambio, lee su propio `aplicacion/.env` (plantilla).

## Índice de patrones

| Patrón | Dónde |
|---|---|
| Acceso a Oracle como el usuario de la sesión; transacción por llamada | `api/src/oracle.service.ts` (`run`) |
| Login/logout/yo con cuentas de BD; mapeo ORA-01017/28000/28001 → 401 | `api/src/auth/auth.controller.ts` |
| Sesiones en memoria con caducidad | `api/src/auth/sesiones.service.ts` |
| Guard global, cookie leída a mano, `@Roles` → 403, `@Publica` | `api/src/auth/sesion.guard.ts`, `api/src/auth/roles.decorator.ts` |
| Pruebas e2e de autenticación sin dependencias (Nest + `fetch`) | `api/src/auth/auth.spec.ts` |
| Controller con rutas fijas antes de `:id`, 404 si el id no es número | `api/src/orders/orders.controller.ts` |
| Rol de BD que habilita una acción (demostración) | `orders.controller.ts`, `@Roles('LX_VENTAS')` en `setStatus` (~l.130) |
| Secuencia del PRE-INSERT | `api/src/orders/orders.service.ts` `insertOrder` (~l.210), `insertItem` (~l.225) |
| Maestro-detalle guardado en una transacción (COMMIT_FORM) | `orders.service.ts` `commit` (~l.131) |
| Paquete con parámetros OUT | `orders.service.ts` `totals` (~l.158) |
| Llamada a procedimiento que cambia estado | `orders.service.ts` `setStatus` (~l.173) |
| Función de la BD por ítem (WHEN-VALIDATE-ITEM) | `orders.service.ts` `unitPrice` (~l.182) |
| Reglas del `.fmb` reimplementadas con `// Origen:` | `api/src/orders/rules.ts` |
| ORA-200xx → 409 `{code, message}` | `api/src/orders/oracle-error.filter.ts` (plantilla: rango 20000..20999) |
| DTO con class-validator | `api/src/orders/dto.ts` |
| Listado con filtros/orden/paginación en la URL (WHEN-NEW-FORM-INSTANCE) | `web/src/features/orders/orders-list.tsx` (`useTableUrlState`, ~l.147) |
| Pantalla maestro-detalle, estado "sucio" | `web/src/features/orders/order-detail.tsx` (`dirty`, ~l.132) |
| Navegación entre registros (FIRST/NEXT/...) | `order-detail.tsx` (~l.142, ~l.320) |
| Botones de estado con COMMIT_FORM previo | `order-detail.tsx` (~l.215) |
| Errores localizados por código + mensaje original | `web/src/lib/api.ts` (`describeError`), `web/src/features/orders/common.tsx` (`showError`) |
| Cliente HTTP con cookie, `SesionExpirada` en 401 | `web/src/lib/api.ts` (`pedir`) |
| Redirección a `/login` sin sesión o al caducar | `web/src/routes/_app/route.tsx` (`beforeLoad`), `web/src/main.tsx` (`alCaducar`) |
| Login y usuario conectado | `web/src/features/auth/login-form.tsx`, `web/src/features/auth/usuario-sesion.tsx` |
| Menú lateral | `web/src/components/layout/data/sidebar-data.ts` |
| Sombra (S1–S5) | `sombra/sombra_orders.py`; trazabilidad con columna Sombra en `TRAZABILIDAD_ORDERS.md` |

## Lo aprendido

- **Conexión (Task 4 del plan):** node-oracledb 26 en modo thin rechaza `createPool({homogeneous: false})` con
  `NJS-089: Heterogeneous Pooling is not supported by node-oracledb in Thin mode` (verificado 2026-12-06). Elegido:
  `oracledb.getConnection` por llamada con las credenciales de la sesión (~20–60 ms en local). Si pesa: un pool
  homogéneo por usuario con cierre por inactividad. `OracleService` es de ámbito REQUEST y lee `req.sesion` (la
  deja el guard), así los services llaman `db.run(fn)` sin manejar sesiones.
- `/health` ya no consulta Oracle (no hay cuenta técnica); Oracle se comprueba al iniciar sesión.
- La cookie viaja entre `localhost:5273` y `localhost:3100`: mismo sitio, así que `SameSite=Strict` funciona con
  `fetch(..., {credentials: 'include'})` y CORS con origen exacto y `credentials: true`.
- `routeTree.gen.ts` lo genera el plugin de Vite: al quitar o agregar rutas, `npx vite build` (o `npm run dev`)
  antes de `tsc`, o el build falla con rutas inexistentes.
- `vite` y `node --env-file` dan prioridad a las variables ya exportadas en el shell sobre el `.env`.
- Sombra: la conexión del camino legado usa autocommit (la API debe ver el estado, como tras el COMMIT de Forms).
  `USER`, `UID`, `SYS_CONTEXT` y `DBMS_*` no son "no cubre": se evalúan en la BD igual que en Forms.
