# Trazabilidad Forms → React + NestJS — módulo <MÓDULO>, formulario <FORM>

Una fila por cada id que da `legacy-extractor cobertura <salida>/modelo/formulario/<FORM>.json TRAZABILIDAD.md`.
La primera celda es el id **entre comillas invertidas** (si no, la fila no cuenta). Estado: `migrado`,
`pendiente` o `no migrado: <razón>`. El paso se cierra con `cobertura` en `Faltan (0)` y `Sobran (0)`.

Columna Sombra: escenario de `sombra/sombra_<form>.py` que lo cubre, `no aplica, solo CRUD`, `no aplica
(interfaz)` o `no cubre (built-in <X>)` (se comprueba en el navegador, `PRUEBAS.md`).

| Id | Elemento | Destino | Sombra | Estado |
|---|---|---|---|---|
| `TRIGGER:FORM.WHEN-NEW-FORM-INSTANCE` | (ejemplo) consulta inicial del bloque | `web/src/routes/_app/<mod>/<form>/index.tsx` (carga al abrir) + `GET /api/<mod>/<form>` | no aplica (interfaz) | migrado |
