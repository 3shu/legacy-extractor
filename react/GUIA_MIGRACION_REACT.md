# Guía de migración Oracle Forms → React + NestJS

Paso a paso para personas; la skill `migrar-react` sigue los mismos pasos. Herramienta **interna**: el cliente solo
recibe el resultado (aplicación, PL/SQL nuevo, trazabilidad, sombra, pruebas, pendientes y recomendación de
seguridad).

Referencias: `react/referencia/equivalencias.md`, `react/referencia/convenciones.md`,
`react/referencia/seguridad.md`, ejemplos reales en `react/referencia/api/` y `react/referencia/web/` (índice en
`react/referencia/LEEME.md`), sombra de ejemplo en `react/referencia/sombra/sombra_orders.py` sobre
`sombra/lx_sombra.py`.

## 1. Preparar al cliente (una vez)

Igual que en APEX: paso 1 de `apex/GUIA_MIGRACION_APEX.md` (convertir en el servidor del cliente, traer bajo NDA a
`clientes/<c>/`, cargar su esquema en `lx-oracle` con el mismo nombre). Además:

- Crear en `lx-oracle` los usuarios y roles de BD del cliente que usan los formularios (o, para probar, usuarios
  como los de `docker/usuarios_prueba.sh`: sinónimos y grants hacia el esquema dueño). Las contraseñas, en `.env`.
- Copiar `react/referencia/convenciones.md` a `clientes/<c>/react/convenciones.md`.

## 2. Analizar

```bash
.venv/bin/legacy-extractor todo --entrada clientes/<c>/convertidos --salida clientes/<c>/salida --modulos clientes/<c>/modulos.yaml
```

Se usan `informes/<MÓDULO>/datos_informe.json`, `migracion/manifiesto_<MOD>.json`,
`modelo/formulario/<FORM>.json` y sus riesgos. Orden: librerías y objetos compartidos, formularios hoja, los que
llaman a otros, el menú al final.

## 3. Migrar un formulario

1. **Contexto:** modelo del formulario (y su XML si hace falta); columnas y constraints reales de la BD
   (`DBA_TAB_COLUMNS`, `DBA_CONSTRAINTS`). No inventar tablas, columnas ni reglas.
2. **Trazabilidad primero:** copiar `react/plantillas/TRAZABILIDAD.md` a `clientes/<c>/react/<MÓDULO>/`; una fila
   por id de `legacy-extractor cobertura`, destino según `equivalencias.md` y columna Sombra (escenario, `no aplica`
   o `no cubre (built-in <X>)`). Ejemplo lleno: `react/referencia/TRAZABILIDAD_ORDERS.md`.
3. **App (primera vez por cliente):** copiar `react/plantillas/aplicacion/` a `clientes/<c>/react/aplicacion/`,
   reemplazar `LX-PLANTILLA` / `LX Plantilla` / `lx-plantilla` (alias, nombre visible, prefijo npm; también en los
   `package-lock.json`), crear `aplicacion/.env` desde `.env.example`, y en `api/` y `web/`:
   `npm ci && npm run build && npm test` en verde.
4. **API:** módulo NestJS del formulario en `api/src/<mod>/<form>/` copiando el patrón de
   `react/referencia/api/`. SQL sin calificar (sinónimos, como Forms). Los paquetes y triggers de BD se invocan; solo
   lo que era lógica del `.fmb` se reimplementa (`rules.ts`, `// Origen: ...`) o va a un paquete nuevo en
   `clientes/<c>/react/<MÓDULO>/sql/`, compilado sin errores. `npm run build && npm test` en verde.
5. **Web:** pantallas en `web/src/features/<mod>/<form>/` y rutas en `web/src/routes/_app/<mod>/<form>...`,
   copiando `react/referencia/web/`; ítem en el menú lateral. `npm run build && npm test` en verde.
6. **Sombra** (obligatoria si el formulario invoca PL/SQL o reimplementa reglas): copiar
   `react/plantillas/sombra_PLANTILLA.py` a `clientes/<c>/react/<MÓDULO>/sombra/sombra_<form>.py`. Camino legado:
   solo lo que vive en la BD y el código del `.fmb` con `:BLOQUE.ITEM` → bind (`bind_items`); camino moderno: la
   API con sesión. Con la API levantada: `.venv/bin/python .../sombra_<form>.py` → **0 diferencias** (código de
   salida 0). Máximo **3 ciclos** de corrección; después el formulario queda `pendiente` con las diferencias en
   `PENDIENTES.md`. Nunca se ajusta un escenario para que coincida sin razón escrita. Solo CRUD sin reglas:
   `sombra: no aplica, solo CRUD`.
7. **Navegador:** API (`npm start`) y web (`npm run dev`) arriba; abrir, entrar con un usuario de BD y recorrer
   `PRUEBAS.md` (de `react/plantillas/PRUEBAS.md`) contra el mismo formulario en el Forms de la VM, comparando
   pantalla y estado de la BD. Lo que no se pueda ver lo confirma el usuario. Los casos que escriben en la BD
   usan ids desechables y se dejan los datos como estaban.
8. **Cerrar:** `legacy-extractor cobertura … TRAZABILIDAD.md` en `Faltan (0)` / `Sobran (0)`; `PENDIENTES.md`,
   `MEJORAS_SEGURIDAD.md` (de `react/plantillas/MEJORAS_SEGURIDAD.md`) y `PATRONES_NUEVOS.md` (de
   `react/plantillas/PATRONES_NUEVOS.md`) al día.

## 4. Validar en la BD del cliente

Con el acceso que dé el cliente (desarrollo): compilar ahí el PL/SQL nuevo y confirmar que funciona con sus objetos
reales. La sombra solo se ejecuta contra `lx-oracle`, nunca contra la BD del cliente (crea datos).

## 5. Entregar

Desde `clientes/<c>/react/`: `aplicacion/` (sin `node_modules`, `dist`, `.env`; con `web/LICENSE` de shadcn-admin),
por módulo `sql/`, `TRAZABILIDAD.md`, `PRUEBAS.md`, `PENDIENTES.md`, resultados de sombra, y `MEJORAS_SEGURIDAD.md`.
Nada de este proyecto (extractor, skills, guías, `sombra/`, referencia) se entrega.
