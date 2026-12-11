# Trazabilidad Forms → React + NestJS — módulo MOD_SINT_LOV, formulario SINT_LOV

Prellenada por `legacy-extractor generar --destino react` (se reescribe en cada ejecución; lo resuelto a mano va
en `MOD_SINT_LOV/TRAZABILIDAD_SINT_LOV.md` y reemplaza aquí su fila). Rutas relativas a `aplicacion/`. Estado: `generado (<patrón>)`,
`pendiente-ia` (tarea en `TAREAS_IA.json`) o `pendiente-humano`. Sombra: pendiente hasta tener la BD del cliente.

| Id | Elemento | Destino | Sombra | Estado |
|---|---|---|---|---|
| `BLOQUE:B01` | bloque | parámetros de la pantalla (`api/src/mod-sint-lov/generado/sint-lov/sint-lov.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B01.CODPOL` | item | parámetro de la pantalla (`web/src/features/mod-sint-lov/generado/sint-lov/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B01.NUMPOL` | item | parámetro de la pantalla (`web/src/features/mod-sint-lov/generado/sint-lov/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `BLOQUE:B02` | bloque | listado paginado + modal (`api/src/mod-sint-lov/generado/sint-lov/sint-lov.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B02.CODPOL` | item | campo del listado y del modal (`web/src/features/mod-sint-lov/generado/sint-lov/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B02.NUMPOL` | item | campo del listado y del modal (`web/src/features/mod-sint-lov/generado/sint-lov/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B02.CODPLAN` | item | campo del listado y del modal (`web/src/features/mod-sint-lov/generado/sint-lov/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `LOV:LV_PROD` | lov | lista de valores del campo (`api/src/mod-sint-lov/generado/sint-lov/sint-lov.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `LOV:LV_POL` | lov | lista de valores del campo (`api/src/mod-sint-lov/generado/sint-lov/sint-lov.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `LOV:LV_PLAN` | lov | lista de valores del campo (`api/src/mod-sint-lov/generado/sint-lov/sint-lov.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `GRUPO_REGISTROS:RG_PROD` | grupo_registros | consulta de la LOV (`api/src/mod-sint-lov/generado/sint-lov/sint-lov.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `GRUPO_REGISTROS:RG_POL` | grupo_registros | consulta de la LOV (`api/src/mod-sint-lov/generado/sint-lov/sint-lov.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `GRUPO_REGISTROS:RG_PLAN` | grupo_registros | consulta de la LOV (`api/src/mod-sint-lov/generado/sint-lov/sint-lov.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
