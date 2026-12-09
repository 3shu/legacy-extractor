# Atribución (motor `react/`)

`react/referencia/` y `react/plantillas/aplicacion/` derivan de `../formstoreact` (demostración propia), que a su vez
reutiliza material de terceros. Cada pieza conserva su licencia.

## 1. aws-samples/sample-oracleforms-to-angular (MIT-0)

- **Origen:** https://github.com/aws-samples/sample-oracleforms-to-angular
- **Licencia:** MIT No Attribution (MIT-0). Texto en [`LICENSE-MIT-0`](LICENSE-MIT-0). Copyright Amazon.com, Inc. or its
  affiliates. MIT-0 no exige aviso: no se entrega al cliente.
- **Material derivado:**

| Archivo aquí | Origen | Cambios |
|---|---|---|
| `referencia/api/` (NestJS) | formstoreact `api/`, que replica el contrato de `app/dotnet_api/Controllers/OrdersController.cs` y `Orders/OrderService.cs` | Variables `LX_REACT_*`, puerto 3100, CORS a la web local, autenticación con cuentas de BD (`src/auth/`) |
| `referencia/sombra/sombra_orders.py` | formstoreact `pipeline/stage5_shadow/shadow_orders.py` (de aws-samples) | Reescrito sobre `sombra/lx_sombra.py`: python-oracledb en lugar de sqlplus, login en la API; escenarios y comparaciones sin cambios |
| `referencia/TRAZABILIDAD_ORDERS.md` | formstoreact `docs/REGLAS_DE_NEGOCIO.md` | Reexpresado con los ids de `legacy-extractor cobertura` |

## 2. shadcn-admin (MIT)

- **Origen:** https://github.com/satnaing/shadcn-admin (commit `a156d9b`, versión 2.2.1).
- **Licencia:** MIT, Copyright (c) 2024 Sat Naing. Texto en `referencia/web/LICENSE` y `plantillas/aplicacion/web/LICENSE`.
  **Se entrega al cliente** dentro de su `aplicacion/web/` (la licencia lo exige).
- **Material:** `referencia/web/` y `plantillas/aplicacion/web/` parten de la plantilla tal como la dejó formstoreact
  (configuración Vite/TanStack/Tailwind, `components/ui`, `components/data-table`, `components/layout`, proveedores,
  páginas de error). Cambios aquí: `.env` de la raíz de legacy-extractor, puerto 5273, pantalla de login
  (`routes/login.tsx`, `features/auth/`), `lib/api.ts` con sesión; en la plantilla, sin las pantallas de ORDERS.

## 3. Componentes referenciados (no incluidos)

- Paquetes npm de los `package-lock.json` (cada uno con su licencia; se descargan con `npm ci`).
