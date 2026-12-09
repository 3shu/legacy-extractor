---
name: migrar-apex
description: Migra un módulo (o un formulario) de un cliente de Oracle Forms a Oracle APEX 26.2 en APEXlang, con paquetes PL/SQL, trazabilidad completa y pruebas de equivalencia, a partir de la salida de legacy-extractor. Usar cuando se pida "migra el módulo X a APEX", "pasa el formulario Y a APEX" o "/migrar-apex <cliente> <MÓDULO> [<FORM>]".
---

# Migrar Forms → APEX

Argumentos: `<cliente> <MÓDULO> [<FORM>]`. Sin `<FORM>`, se migran todos los formularios del módulo en el orden
del informe. Si falta algo, pídelo y lista lo disponible (`ls clientes/<cliente>/salida/informes`).

Antes de empezar lee: `apex/GUIA_MIGRACION_APEX.md` (el flujo), `apex/referencia/equivalencias.md`,
`apex/referencia/convenciones.md`, `apex/referencia/seguridad.md` y `apex/referencia/LEEME.md` (dónde está cada
patrón APEXlang y lo aprendido del lenguaje). Entorno: `docs/guia-apex-local.md`.

## Principios (no negociables)

1. **La BD es la fuente de verdad.** Los paquetes y triggers que ya existen se invocan, no se reescriben.
2. **Fase 1 = replicar, no mejorar.** Mismo comportamiento, mensajes y reglas que el Forms. Las mejoras van a
   `MEJORAS_SEGURIDAD.md` o `PENDIENTES.md`, no al código.
3. **Origen de cada regla:** `-- Origen: <trigger o unidad>` en PL/SQL; `comments { comments: Origen: ... }` en
   APEXlang (APEXlang no admite `--`).
4. **Nada se pierde en silencio:** todo id de `legacy-extractor cobertura` tiene fila en `TRAZABILIDAD.md`, con
   destino o `no migrado: <razón>`.
5. **No inventar:** tablas, columnas, reglas y valores salen del modelo, del XML o de la BD. Lo no verificado se
   marca `SUPUESTO:`.
6. **Nada se da por migrado sin importarlo y abrirlo.** Autenticación: cuentas de BD.
7. **Todo se crea en archivos, nunca en el App Builder.** La aplicación, sus páginas y componentes compartidos se
   escriben en APEXlang y entran a APEX solo con `apex import`. No uses el App Builder ni sus asistentes (ni en
   Chrome ni de ningún modo) para crear o modificar nada: lo que no está en `aplicacion/` no existe. El navegador
   solo abre la aplicación ya importada para probarla (paso 5).
8. **No escribas APEXlang de memoria:** copia el patrón de `apex/referencia/apexlang/` y comprueba propiedades y
   valores en `apexlang_meta_data.json` (ruta en `apex/referencia/LEEME.md`).
9. **Interfaz tal cual y paginación estándar.** Etiquetas, títulos, botones y opciones del menú se copian del
   Forms sin traducir ni renombrar; el menú muestra solo las opciones del menú de Forms, nunca `MOD_*`. La
   navegación entre registros usa la paginación estándar, no botones propios. **Todo bloque sobre tabla de un
   registro se migra como listado paginado + formulario modal** para alta, cambio y borrado; los botones
   first/PRE/Next/last del Forms no se copian (convenciones: Menú, Interfaz tal cual, Listado + modal).

## Flujo por formulario

Salida en `clientes/<cliente>/apex/` (ver convenciones): `aplicacion/` (APEXlang de la única app),
`<MÓDULO>/sql/`, `<MÓDULO>/TRAZABILIDAD.md`, `<MÓDULO>/PRUEBAS.md`, `<MÓDULO>/PENDIENTES.md`, `MEJORAS_SEGURIDAD.md`.
Plantillas en `apex/plantillas/`.

1. **Contexto:** `clientes/<c>/salida/informes/<MÓDULO>/datos_informe.json`, `migracion/manifiesto_<MOD>.json`,
   `modelo/formulario/<FORM>.json` (riesgos incluidos) y, si hace falta, el XML convertido. Columnas y
   constraints reales con SQLcl (`DBA_TAB_COLUMNS`, `DBA_CONSTRAINTS`).
2. **Trazabilidad antes de generar:** una fila por id de
   `.venv/bin/legacy-extractor cobertura clientes/<c>/salida/modelo/formulario/<FORM>.json <TRAZABILIDAD.md>`,
   con el destino según `equivalencias.md`.
3. **PL/SQL:** `<MOD>_<FORM>_PKG` en `sql/`; compilar con SQLcl contra `lx-oracle` (credenciales de `.env`,
   nunca en archivos) hasta 0 errores.
4. **Aplicación (solo la primera vez por cliente):** si no existe `clientes/<c>/apex/aplicacion/`, copiar
   `apex/plantillas/aplicacion/` y reemplazar `LX-PLANTILLA` / `LX Plantilla` / `lx-plantilla` por el alias y el
   nombre del cliente (`convenciones.md`) y el `id` de `deployments/default.json` por el de la app; validar e
   importar. Así nace la app, sin asistente.
   **APEXlang:** agregar páginas y componentes en `aplicacion/` →
   `apex validate -input aplicacion` → corregir → `apex import -input aplicacion` →
   `apex export -applicationid <id> -exptype APEXLANG` (forma canónica). Se importa siempre la carpeta completa.
   **Máximo 3 ciclos fallidos por página**; después, salida de escape: la página se quita de `aplicacion/`, los
   paquetes quedan en `sql/`, el `.apx` que no pasó y los errores de `apex validate` van a `PENDIENTES.md`, y la fila
   queda `pendiente`. No se arma en el App Builder.
5. **Prueba:** abrir la página (Claude in Chrome contra ORDS) y recorrer `PRUEBAS.md` contra el mismo formulario
   en el Forms de la VM, comparando pantalla y estado de la BD. Lo que no puedas ver, pídele al usuario que lo
   confirme; no lo marques como igual por tu cuenta.
6. **Cierre:** `cobertura` en `Faltan (0)` y `Sobran (0)`; `PENDIENTES.md` y `MEJORAS_SEGURIDAD.md` al día.
   Resumen al usuario: qué quedó migrado y probado, qué quedó pendiente y por qué.

## Límites

- Fuera de `clientes/<cliente>/apex/` solo lees; no modificas el extractor, `apex/` ni otros clientes.
- Solo la BD local (`lx-oracle`) para compilar e importar. En la BD del cliente, solo lo que el usuario pida y
  con el acceso que dé (paso 4 de la guía).
- `USER`, roles de sesión y privilegios del usuario en el código Forms: revisar uno a uno (`seguridad.md`).
- Reports (`.rdf`) no se migran con esta skill: van a `PENDIENTES.md`.
