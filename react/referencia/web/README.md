# Frontend React del módulo ORDERS

Basado en la plantilla [shadcn-admin](https://github.com/satnaing/shadcn-admin) (MIT, ver `LICENSE` y `../ATRIBUCION.md`).
Stack: React 19, Vite 8, TanStack Router (rutas por archivos en `src/routes`), TanStack Query y Table, Tailwind CSS 4, shadcn/ui (Radix).

```bash
npm install     # dependencias
npm run dev     # servidor de desarrollo en LX_REACT_WEB_PORT (5273 por defecto); requiere la API en VITE_API_URL
npm run build   # verificación de tipos (tsc) + build de producción en dist/
npm test        # Vitest: total de línea nvl(qty,0)*nvl(price,0) y localización de errores ORA
```

Las variables se leen del `.env` de la raíz (`VITE_API_URL`, `WEB_PORT`).

## Pantallas

| Ruta | Qué hace | Origen en ORDERS.fmb |
|---|---|---|
| `/ordenes` | Listado con búsqueda, filtros por estado y tipo, orden y paginación (estado en la URL) | WHEN-NEW-FORM-INSTANCE (EXECUTE_QUERY) |
| `/ordenes/:id` | Maestro-detalle: encabezado, grilla editable de líneas, totales y botones de estado | bloques ORDERS, ORDER_ITEMS y CTRL |
| `/ordenes/nueva` | Orden nueva (nace en `Open`; el ID lo asigna la API al guardar) | CREATE_RECORD + PRE-INSERT |

Código propio: `src/lib/api.ts` (cliente tipado y localización de errores) y `src/features/orders/`.
