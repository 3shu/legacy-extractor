# Guía de migración Oracle Forms → Oracle APEX 26.2

Paso a paso para personas; la skill `migrar-apex` sigue los mismos pasos. Herramienta **interna**: el cliente solo
recibe el resultado (aplicación, paquetes, trazabilidad, pruebas, pendientes y recomendación de seguridad).

Entorno: `docs/guia-apex-local.md` (APEX + ORDS + SQLcl en `lx-oracle`). Referencias: `apex/referencia/equivalencias.md`,
`apex/referencia/convenciones.md`, `apex/referencia/seguridad.md`, ejemplos reales en `apex/referencia/apexlang/`
(índice en `apex/referencia/LEEME.md`).

## 1. Preparar al cliente (una vez)

1. **En el servidor del cliente** solo corre la fase convertir: `convert/convertir.py` (`.fmb` → XML, `.pll` →
   `.pld`, `.rdf` → XML). Opcional: `legacy-extractor db-extraer` (solo SELECT).
2. **Se trae al proyecto, bajo NDA**, a `clientes/<c>/` (fuera de git): los convertidos, la instantánea
   `.lxbd.json` y el **DDL + código** de los objetos de BD que usan los formularios (tablas, vistas, secuencias,
   paquetes, funciones, triggers) y datos de prueba si los hay. El cliente lo entrega con Data Pump (`expdp` de
   estructura + datos de prueba) o con `DBMS_METADATA` / `ddl` de SQLcl.
3. **Cargar ese esquema en `lx-oracle`** (FREEPDB1), con el mismo nombre de esquema que en el cliente.
4. Crear el workspace del cliente sobre ese esquema (como `LX_MIGRA` en `docker/apex/instalar_apex.sh`) y copiar
   `apex/referencia/convenciones.md` a `clientes/<c>/apex/convenciones.md`.

## 2. Analizar

```bash
.venv/bin/legacy-extractor todo --entrada clientes/<c>/convertidos --salida clientes/<c>/salida --modulos clientes/<c>/modulos.yaml
```

Se usan: `informes/<MÓDULO>/datos_informe.json` (alcance, orden), `migracion/manifiesto_<MOD>.json`,
`modelo/formulario/<FORM>.json` y los riesgos de cada artefacto. Orden de trabajo: lo que el grafo pone primero
(librerías y objetos compartidos), luego formularios hoja, luego los que llaman a otros, al final el menú.

## 3. Migrar un formulario

1. **Contexto:** modelo del formulario y, si hace falta, su XML; columnas y constraints reales de la BD
   (SQLcl o `DBA_TAB_COLUMNS`). No inventar tablas, columnas ni reglas.
2. **Aplicación (primera vez por cliente):** nace de `apex/plantillas/aplicacion/` (copiar a
   `clientes/<c>/apex/aplicacion/`, reemplazar `LX-PLANTILLA` / `LX Plantilla` / `lx-plantilla` por alias y nombre
   del cliente y el `id` en `deployments/default.json`). **Nunca se usa el App Builder** ni sus asistentes.
3. **Generar:** lo mecánico lo escribe el generador.

   ```bash
   .venv/bin/legacy-extractor clasificar clientes/<c>/salida --cliente clientes/<c>/config
   .venv/bin/legacy-extractor planificar clientes/<c>/salida --cliente clientes/<c>/config
   .venv/bin/legacy-extractor generar clientes/<c>/salida <MÓDULO> --destino apex --destino-dir clientes/<c>/apex
   ```

   Resultado: por bloque, listado (Interactive Report) y modal (región form, clave ROWID) en el rango del módulo
   (`convenciones.md`), el menú, las LOV sin binds, `clientes/<c>/apex/<MÓDULO>/generado/` (`TRAZABILIDAD_<FORM>.md`
   prellenada, `TAREAS_IA.json`) y, una sola vez, el paquete manual `<MÓDULO>/sql/<mod>_<form>_manual_pkg.sql` con
   los ganchos `al_cargar`, `validar`, `antes_de_guardar` y `despues_de_guardar`. Lo generado no se edita: se
   reescribe en cada ejecución.
4. **Resolver las tareas:** cada entrada de `TAREAS_IA.json` va al paquete manual (`-- Origen: <id>`; ítems con
   `v()` y `apex_util.set_session_state`) o, si necesita interfaz propia, a una página manual `<base>+50..99`
   copiando el patrón de `apex/referencia/apexlang/`. Los paquetes que ya existen en la BD se invocan, no se copian.
   Por cada id resuelto, una fila en `clientes/<c>/apex/<MÓDULO>/TRAZABILIDAD_<FORM>.md` (a mano). Volver a generar
   hasta 0 tareas y levantar con `scripts/apex.sh subir <c>` (compila `*/sql/*.sql`, `apex validate`, `apex import`).
   Máximo **3 ciclos** fallidos por página manual: después, salida de escape (la página sale de `aplicacion/`; su
   `.apx` y los errores van a `PENDIENTES.md`; la fila queda `pendiente`). `apex export` no se ejecuta sobre
   `aplicacion/`: lo generado es la fuente.
5. **Probar:** abrir la página en el navegador y recorrer `PRUEBAS.md` (copiada de `apex/plantillas/PRUEBAS.md`)
   contra el mismo formulario en Forms (VM o cliente), comparando pantalla y estado de la BD.
6. **Cerrar:** `legacy-extractor cobertura … <MÓDULO>/generado/TRAZABILIDAD_<FORM>.md` en `Faltan (0)` / `Sobran (0)`; `PENDIENTES.md` al día.
   Nada se da por migrado sin el paso 5.

## 4. Validar en la BD del cliente

Con el acceso que dé el cliente (desarrollo): compilar ahí los paquetes y funciones nuevos o modificados y
confirmar que funcionan con sus objetos reales. No se instala la aplicación en su entorno durante el trabajo.

## 5. Entregar

Por módulo, desde `clientes/<c>/apex/`: la aplicación (APEXlang y su exportación SQL para instalar), `sql/`,
`TRAZABILIDAD.md`, `PRUEBAS.md`, `PENDIENTES.md` y `MEJORAS_SEGURIDAD.md` (de `apex/plantillas/MEJORAS_SEGURIDAD.md`).
Nada de este proyecto (extractor, skills, guías) se entrega.
