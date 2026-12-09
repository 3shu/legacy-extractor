# Pendientes — módulo <MÓDULO>

Lo que no se migró o quedó a medias, con razón y qué hace falta. Cada entrada tiene su fila
`no migrado: <razón>` o `pendiente` en `TRAZABILIDAD.md`.

| Elemento | Razón | Qué hace falta | Responsable |
|---|---|---|---|
| (ejemplo) `trigger:BLOQUE.KEY-NEXT-ITEM` | Navegación propia de Forms sin equivalente | Nada (se descarta) | — |

## Páginas que no pasaron `apex validate` / `apex import` (salida de escape)

Tras 3 ciclos fallidos la página sale de `aplicacion/` y los paquetes quedan en `sql/`. Aquí van el `.apx` que no
pasó, los errores de `apex validate` (archivo/línea/tipo) y qué falta averiguar del lenguaje. No se arma en el App
Builder: se corrige el `.apx` y se vuelve a importar.
