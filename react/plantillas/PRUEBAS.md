# Pruebas de equivalencia — módulo <MÓDULO>, formulario <FORM>

Cada caso se hace en el Forms (VM o cliente) y en la pantalla React con los mismos datos, y se compara la
pantalla **y el estado de la BD** (filas insertadas/actualizadas, mensajes, secuencias). Nada se da por migrado
sin abrirlo en el navegador. Lo que la skill no puede ver lo confirma el usuario (columna "Confirmó").
Los casos `no cubre (built-in <X>)` de la trazabilidad tienen aquí su fila.

| # | Caso | Pasos | Esperado (Forms) | Resultado React | Igual | Confirmó |
|---|---|---|---|---|---|---|
| 1 | (ejemplo) Alta válida | … | fila nueva en `<TABLA>` | | | |
| 2 | (ejemplo) Regla que rechaza | … | mensaje exacto `ORA-200xx …` | | | |
| 3 | (ejemplo) Usuario sin el rol | entrar con un usuario sin `<ROL>` | opción no visible / rechazada | | | |
