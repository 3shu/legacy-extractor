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
2. **App (primera vez por cliente):** copiar `react/plantillas/aplicacion/` a `clientes/<c>/react/aplicacion/`,
   reemplazar `LX-PLANTILLA` / `LX Plantilla` / `lx-plantilla` (alias, nombre visible, prefijo npm; también en los
   `package-lock.json`), crear `aplicacion/.env` desde `.env.example`, y en `api/` y `web/`:
   `npm ci && npm run build && npm test` en verde.
3. **Generar:** lo mecánico lo escribe el generador.

   ```bash
   .venv/bin/legacy-extractor clasificar clientes/<c>/salida --cliente clientes/<c>/config
   .venv/bin/legacy-extractor planificar clientes/<c>/salida --cliente clientes/<c>/config
   .venv/bin/legacy-extractor generar clientes/<c>/salida <MÓDULO> --destino react --destino-dir clientes/<c>/react
   ```

   Resultado: código en `aplicacion/` (`api/src/<mod>/generado/`, `web/src/features/<mod>/generado/`), puntos de
   extensión `manual/<form>/reglas.ts` (api y web; se crean una vez y nunca se sobrescriben) y
   `clientes/<c>/react/<MÓDULO>/generado/` con `TRAZABILIDAD_<FORM>.md` prellenada y `TAREAS_IA.json`. Lo que está
   en `generado/` no se edita: se reescribe en cada ejecución. Ejemplo con tiempos reales:
   `docs/guia-levantar-local.md` §3.
4. **Resolver las tareas:** cada entrada de `TAREAS_IA.json` se resuelve en `manual/<form>/reglas.ts` (`// Origen:
   <id>`), copiando patrones de `react/referencia/`. Los paquetes y triggers de BD se invocan; PL/SQL nuevo, solo si
   hace falta, en `clientes/<c>/react/<MÓDULO>/sql/`. Por cada id resuelto, una fila en
   `clientes/<c>/react/<MÓDULO>/TRAZABILIDAD_<FORM>.md` (a mano) con estado `migrado`, `no migrado: <razón>` o
   `pendiente-humano: <razón>` y la columna Sombra (escenario, `no aplica` o `no cubre (built-in <X>)`).
5. **Volver a generar** hasta 0 tareas (`generar` copia las filas a mano en la trazabilidad generada y las quita de
   `TAREAS_IA.json`); `npm run build && npm test` en verde en `api/` y `web/`.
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
8. **Cerrar:** `legacy-extractor cobertura … <MÓDULO>/generado/TRAZABILIDAD_<FORM>.md` en `Faltan (0)` / `Sobran (0)`; `PENDIENTES.md`,
   `MEJORAS_SEGURIDAD.md` (de `react/plantillas/MEJORAS_SEGURIDAD.md`) y `PATRONES_NUEVOS.md` (de
   `react/plantillas/PATRONES_NUEVOS.md`) al día.

## 4. Validar en la BD del cliente

Con el acceso que dé el cliente (desarrollo): compilar ahí el PL/SQL nuevo y confirmar que funciona con sus objetos
reales. La sombra solo se ejecuta contra `lx-oracle`, nunca contra la BD del cliente (crea datos).

## 5. Entregar

Desde `clientes/<c>/react/`: `aplicacion/` (sin `node_modules`, `dist`, `.env`; con `web/LICENSE` de shadcn-admin),
por módulo `sql/`, `TRAZABILIDAD.md`, `PRUEBAS.md`, `PENDIENTES.md`, resultados de sombra, y `MEJORAS_SEGURIDAD.md`.
Nada de este proyecto (extractor, skills, guías, `sombra/`, referencia) se entrega.
