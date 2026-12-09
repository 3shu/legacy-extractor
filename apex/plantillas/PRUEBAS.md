# Pruebas de equivalencia — módulo <MÓDULO>, formulario <FORM>

Cada caso se hace en el Forms (VM o cliente) y en la página APEX con los mismos datos, y se compara la pantalla
**y el estado de la BD** (filas insertadas/actualizadas, mensajes, secuencias). Nada se da por migrado sin
importarlo y abrirlo. Lo que la skill no puede ver lo confirma el usuario (columna "Confirmó").

| # | Caso | Pasos | Esperado (Forms) | Resultado APEX | Igual | Confirmó |
|---|---|---|---|---|---|---|
| 1 | (ejemplo) Alta válida | … | fila nueva en `<TABLA>` | | | |
| 2 | (ejemplo) Regla que rechaza | … | mensaje exacto `ORA-200xx …` | | | |
