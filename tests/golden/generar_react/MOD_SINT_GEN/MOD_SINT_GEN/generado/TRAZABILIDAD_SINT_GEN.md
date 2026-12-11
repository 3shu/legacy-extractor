# Trazabilidad Forms → React + NestJS — módulo MOD_SINT_GEN, formulario SINT_GEN

Prellenada por `legacy-extractor generar --destino react` (se reescribe en cada ejecución; lo resuelto a mano va
en `MOD_SINT_GEN/TRAZABILIDAD_SINT_GEN.md` y reemplaza aquí su fila). Rutas relativas a `aplicacion/`. Estado: `generado (<patrón>)`,
`pendiente-ia` (tarea en `TAREAS_IA.json`) o `pendiente-humano`. Sombra: pendiente hasta tener la BD del cliente.

| Id | Elemento | Destino | Sombra | Estado |
|---|---|---|---|---|
| `BLOQUE:B01` | bloque | listado paginado + modal (`api/src/mod-sint-gen/generado/sint-gen/sint-gen.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B01.CODCLI` | item | campo del listado y del modal (`web/src/features/mod-sint-gen/generado/sint-gen/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B01.NOMBRE` | item | campo del listado y del modal (`web/src/features/mod-sint-gen/generado/sint-gen/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `BLOQUE:B02` | bloque | listado paginado + modal (`api/src/mod-sint-gen/generado/sint-gen/sint-gen.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `TRIGGER:B02.POST-QUERY` | trigger | lookup ejecutado por fila al consultar (`api/src/mod-sint-gen/generado/sint-gen/sint-gen.service.ts`) | pendiente (sin BD del cliente) | generado (lookup_descripcion@1) |
| `TRIGGER:B02.WHEN-VALIDATE-RECORD` | trigger | `api/src/mod-sint-gen/manual/sint-gen/reglas.ts` (TAREAS_IA.json): acciones_condicionales@1: delegacion sin generador en este destino | pendiente (sin BD del cliente) | pendiente-ia |
| `ITEM:B02.CODCLI` | item | campo del listado y del modal (`web/src/features/mod-sint-gen/generado/sint-gen/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B02.NUMPOL` | item | campo del listado y del modal (`web/src/features/mod-sint-gen/generado/sint-gen/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B02.ESTADO` | item | campo del listado y del modal (`web/src/features/mod-sint-gen/generado/sint-gen/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B02.DESCRAMO` | item | campo calculado por lookup (`web/src/features/mod-sint-gen/generado/sint-gen/definicion.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `ITEM:B02.ANULAR` | item | `api/src/mod-sint-gen/manual/sint-gen/reglas.ts` (TAREAS_IA.json): ítem boton: su acción está en sus triggers | pendiente (sin BD del cliente) | pendiente-ia |
| `TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED` | trigger | `api/src/mod-sint-gen/manual/sint-gen/reglas.ts` (TAREAS_IA.json): patron_parcial: asignar_items@1, token 5 | pendiente (sin BD del cliente) | pendiente-ia |
| `RELACION:B01_B02` | relacion | maestro-detalle (`api/src/mod-sint-gen/generado/sint-gen/sint-gen.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `LOV:LV_RAMOS` | lov | lista de valores del campo (`api/src/mod-sint-gen/generado/sint-gen/sint-gen.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
| `GRUPO_REGISTROS:RG_RAMOS` | grupo_registros | consulta de la LOV (`api/src/mod-sint-gen/generado/sint-gen/sint-gen.service.ts`) | pendiente (sin BD del cliente) | generado (estructura) |
