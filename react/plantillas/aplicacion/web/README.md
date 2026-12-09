# Frontend React de LX Plantilla

Basado en la plantilla [shadcn-admin](https://github.com/satnaing/shadcn-admin) (MIT, ver `LICENSE`).
Pila: React 19, Vite 8, TanStack Router (rutas por archivos en `src/routes`), TanStack Query y Table, Tailwind CSS 4,
shadcn/ui (Radix).

```bash
npm ci          # dependencias (versiones de package-lock.json)
npm run dev     # servidor de desarrollo en LX_REACT_WEB_PORT (5273 por defecto); requiere la API en VITE_API_URL
npm run build   # verificación de tipos (tsc) + build de producción en dist/
npm test        # Vitest
```

Las variables se leen del `.env` indicado en `vite.config.ts` (`envDir`).

## Pantallas

| Ruta | Qué hace |
|---|---|
| `/login` | Inicio de sesión con el usuario de la base de datos |
| `/` | Inicio; el menú lateral (`src/components/layout/data/sidebar-data.ts`) lista los formularios migrados |

Cada formulario migrado agrega `src/features/<mod>/<form>/` y `src/routes/_app/<mod>/<form>...`.
