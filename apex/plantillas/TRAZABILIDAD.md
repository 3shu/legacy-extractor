# Trazabilidad Forms → APEX — módulo <MÓDULO>, formulario <FORM>

Una fila por cada id que da `legacy-extractor cobertura <salida>/modelo/formulario/<FORM>.json TRAZABILIDAD.md`.
La primera celda es el id **entre comillas invertidas** (si no, la fila no cuenta). Estado: `migrado`,
`pendiente` o `no migrado: <razón>`. El paso se cierra con `cobertura` en `Faltan (0)` y `Sobran (0)`.

| Elemento | Qué hace | Destino APEX | Dónde | Estado |
|---|---|---|---|---|
| `trigger:FORM.WHEN-NEW-FORM-INSTANCE` | (ejemplo) inicializa variables globales | Proceso `beforeHeader` | página 1000, `process inicializar` | migrado |
