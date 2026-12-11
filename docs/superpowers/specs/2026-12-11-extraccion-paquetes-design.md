# Paso 12e — Extracción de PL/SQL a paquetes de BD (diseño, 2026-12-11)

Desarrolla §7 de `2026-12-09-pipeline-hibrido-design.md`. Decisiones de Mario del 2026-12-11: opción (b) para los
mensajes de error y enfoque 2 (paquete generado; la IA solo conecta la llamada).

## 1. Intención

Los triggers y unidades que solo trabajan con datos hoy llegan a la IA como `pendiente_ia`, y la IA los
reimplementa dos veces (TypeScript en React, PL/SQL de página en APEX). Si se extraen de forma determinista a un
paquete de BD:

- hay una sola implementación para los dos destinos, casi literal respecto del original;
- la IA ya no reimplementa la lógica, solo conecta una llamada cuya firma recibe hecha;
- la equivalencia se puede probar dentro de la BD, sin depender de un destino.

**Éxito:** en formstoreact, el paquete de ORDERS compila en `lx-oracle` (`APP_DATA`), la prueba de equivalencia
da 0 diferencias y las tareas de MOD_ORDERS (APEX) que caen en el paquete se resuelven llamándolo.

**No es objetivo (por ahora):**
- conectar las llamadas en las plantillas de los emisores (camino 1); se hará después, solo para los tipos de
  trigger que más se repitan en La Regional;
- código con `:GLOBAL`, `:PARAMETER` o `:SYSTEM`, built-ins de Forms (salvo la traducción de §3.3), MESSAGE suelto,
  COMMIT/ROLLBACK, `FORMS_DDL`, SQL dinámico;
- lógica sin SQL (p. ej. `:A := :B * :C`): un viaje a la BD para una cuenta no compensa;
- instalar nada en una BD de cliente: eso lo decide el cliente con su DBA (implicación contractual).

**Sería un fracaso aunque funcione:** que el paquete cambie el comportamiento sin que lo detecte nada, o que
el extractor genere un paquete con código que no se puede explicar desde el original (todo procedimiento
lleva `-- Origen: <id>`, y el cuerpo es el original con solo los cambios mecánicos de §3.3).

## 2. Restricciones

- `planificar` sigue siendo determinista, sin red y sin IA. La generación del paquete va ahí; la compilación y
  la prueba (con red y DDL) van aparte, en `sombra/`, como el modo sombra actual.
- Identificadores ≤ 30 caracteres (la BD de La Regional es 10.2).
- Desactivado por defecto: `clientes/<c>/config/generacion.yaml` → `extraer_paquetes: true` para activarlo
  (crear objetos en el esquema del cliente requiere su aprobación).
- Nada de nombres ni código de clientes en `src/` ni en los fixtures; fixture sintético propio.

## 3. Diseño

### 3.1 Qué se extrae (candidatos)

Un trigger o unidad de programa se extrae si se cumple todo lo siguiente:

1. Su vía en el plan sería `pendiente_ia` (lo `generado` o `pendiente_humano` no se toca).
2. Tiene al menos un acceso a la BD: SQL estático (hallazgos `consulta`, o `transaccion` que sea DML:
   INSERT/UPDATE/DELETE/MERGE/SELECT … FOR UPDATE) o una `llamada` a un objeto de la instantánea de BD.
3. Todos sus hallazgos son de esas categorías, de `referencia_item` sobre `:BLOQUE.ITEM`, de `control_errores`
   de PL/SQL (RAISE, EXCEPTION, WHEN OTHERS, SQLERRM) o del patrón de error de §3.3.
4. Toda `llamada` se resuelve a la instantánea de BD (`objeto_bd`) o a otra unidad del mismo formulario que
   también se extrae (va al paquete como privada). Una llamada a una librería (`.pll`) o a algo sin resolver lo
   descarta.
5. Unidades de programa: solo si no referencian ítems (con su firma original, sin parámetros añadidos).

Lo que no cumple sigue como hoy (`pendiente_ia` con su razón). Se registra cuál regla lo descartó
(`paquete_descartado: "<regla>"` en el elemento del plan), para medir en La Regional.

### 3.2 Firma

- Cada `:BLOQUE.ITEM` → parámetro `p_<item>` (si dos bloques comparten nombre de ítem: `p_<bloque>_<item>`).
  Solo lectura → `IN`; solo escritura → `OUT`; ambos → `IN OUT`.
- Ítem pasado como argumento a una llamada (el analizador da `acceso` vacío porque la rutina podría declararlo
  OUT) → `IN OUT`. Es siempre correcto en PL/SQL (vale para IN y OUT de la rutina llamada), así que no va a revisión.
- Tipo: el del ítem en el modelo (`NUMBER`, `VARCHAR2`, `DATE`; sin longitud, como exige PL/SQL en parámetros).
  Tipo desconocido → `VARCHAR2` y nota en el `-- Origen:`.
- Cuerpo: el original con `:BLOQUE.ITEM` → `p_<item>` (recorriendo tokens del lexer, sin tocar cadenas ni
  comentarios) y las traducciones de §3.3. Nada más.

### 3.3 Traducción del error de Forms (opción b)

- `MESSAGE(x)` → `v_lx_mensaje := x;` (variable local `VARCHAR2(4000)` del procedimiento, inicial NULL).
- `RAISE FORM_TRIGGER_FAILURE` → `RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje);`.
- Condición: cada MESSAGE debe ir seguido, en la misma secuencia de sentencias (mismo nivel de anidamiento, sin
  salir de su IF/LOOP/BEGIN), por un `RAISE FORM_TRIGGER_FAILURE`. Puede haber otras sentencias en medio (p. ej.
  `CLOSE cursor`). Un MESSAGE sin RAISE detrás es informativo y descarta el bloque.
- Un RAISE FORM_TRIGGER_FAILURE sin MESSAGE previo → error -20000 con mensaje NULL (el destino muestra un texto
  genérico, como Forms, que no muestra nada).
- Código único -20000: el destino muestra el texto del error y no distingue por código.

### 3.4 Nombres y salida

- Paquete por formulario: `LX_<FORM>`. Procedimiento por trigger: `<BLOQUE>_<ITEM>_<EVENTO>` sin guiones; la
  unidad conserva su nombre.
- Si un nombre supera 30 caracteres: se corta a 25 + `_` + 4 hex del sha1 del nombre completo (determinista y
  estable mientras no cambie el id).
- Si `LX_<FORM>` ya existe en la instantánea de BD con otro contenido, `planificar` avisa y no genera ese paquete.
- `planificar` escribe `<salida>/plan/paquetes/LX_<FORM>.pks` y `.pkb` (se borran y reescriben con `plan/`).
  Cada procedimiento lleva `-- Origen: <id de cobertura>`.
- El elemento del plan sigue en `pendiente_ia` (las cifras generado/IA/humano no cambian de significado) con:
  ```json
  {"via": "pendiente_ia", "razon": "extraído a LX_ORDERS.ORDER_ITEMS_PRE_INSERT: conectar la llamada",
   "paquete": {"nombre": "LX_ORDERS", "procedimiento": "ORDER_ITEMS_PRE_INSERT",
               "parametros": [{"nombre": "p_item_id", "item": "ORDER_ITEMS.ITEM_ID", "modo": "OUT", "tipo": "NUMBER"}],
               "error": -20000}}
  ```
- `generar` (los dos destinos) copia los paquetes del módulo a `<destino>/<MÓDULO>/sql/` (se reescriben siempre)
  y pasa `paquete` tal cual a `TAREAS_IA.json`.
- Skills `migrar-react` / `migrar-apex`: una tarea con `paquete` se resuelve llamando al procedimiento (el ítem
  → parámetro según `parametros`; ORA-20000 → mensaje de error en pantalla); no se reimplementa la lógica.

### 3.5 Compilación y equivalencia (`sombra/lx_paquetes.py`)

`.venv/bin/python sombra/lx_paquetes.py <salida> <FORM>`: solo contra `lx-oracle`, con `LX_SOMBRA_*` (como
`lx_sombra.py`).

1. `CREATE OR REPLACE` de `.pks` y `.pkb`; cualquier error de compilación (`USER_ERRORS`) es una diferencia.
2. Por procedimiento, casos de entrada deterministas: para cada parámetro IN / IN OUT, los valores de su columna
   en la tabla del bloque (`SELECT DISTINCT … ORDER BY 1 FETCH FIRST 3 ROWS ONLY`) más NULL; si el ítem no tiene
   columna: NULL, 0, 1 / NULL, `'A'` / NULL, una fecha fija. Producto cartesiano limitado a 20 casos, en orden fijo.
3. Camino legado: el bloque original con `:BLOQUE.ITEM` → bind y la misma traducción de §3.3. Camino paquete:
   la llamada al procedimiento. Cada caso, entre un SAVEPOINT y un ROLLBACK.
4. Se comparan los valores OUT / IN OUT y el error (código y texto). Si el bloque usa una secuencia, los OUT solo
   se comparan por nulidad (NEXTVAL da números distintos en cada camino).
5. Escribe `<salida>/plan/paquetes/RESULTADOS_PAQUETE_<FORM>.md`; código de salida = número de diferencias.

**Qué prueba y qué no:** prueba la envoltura (firma, modos IN/OUT, tipos, sustitución de ítems, unidades
privadas). No prueba la traducción de §3.3, porque los dos caminos la comparten: esa se prueba con casos
sintéticos en `tests/`. Tampoco compara efectos de DML (filas modificadas): solo salidas y errores.

## 4. Enfoques considerados

1. **Paquete + conexión en los dos emisores:** nada para la IA, pero hay que escribir la conexión por tipo de
   trigger en dos plantillas; lo más caro y frágil. Queda para después, por tipo y según la frecuencia.
2. **Paquete generado, la IA conecta (elegido):** lo delicado (extraer, firmar, traducir) es determinista y se
   prueba; la conexión es trivial.
3. **Solo paquete + prueba en BD:** valida la extracción pero no cambia los destinos, así que no cumple «una
   implementación para los dos».

## 5. Pruebas

- `tests/test_paquetes.py` con un fixture sintético (`tests/fixtures/paquetes/`): un caso por regla de §3.1
  (extraído / descartado con su regla), modos IN/OUT/IN OUT, traducción del error (MESSAGE + CLOSE + RAISE,
  MESSAGE suelto descartado, RAISE sin MESSAGE), nombre largo con hash, unidad privada, golden de `.pks/.pkb`.
- Compilación en vivo del paquete del fixture; se omite si `lx-oracle` no está levantada.
- formstoreact: `planificar` con `extraer_paquetes: true` → `LX_ORDERS`; `lx_paquetes.py` → 0 diferencias;
  `generar --destino apex` de MOD_ORDERS y resolución con la skill de las tareas con `paquete`.
- La Regional: solo medir (cuántos se extraen y por qué regla se descartan los demás); sin compilar, porque falta
  su BD de negocio.

## 6. Decisiones del constructor (revisables)

- Paquete `LX_<FORM>` en vez de `<MOD>_<FORM>_PKG`: `planificar` no conoce el módulo, y el nombre de formulario
  ya es único por cliente.
- Generación en `planificar` (neutral) y copia en `generar`.
- `IN OUT` para ítems pasados a llamadas en lugar de mandarlos a revisión.
- Exigir SQL para extraer (excluye `ORDER_ITEMS.QUANTITY.WHEN-VALIDATE-ITEM` de ORDERS).
- Prueba de equivalencia en `sombra/` y no como subcomando del extractor (necesita DDL y red).
- `verificar` no lee `RESULTADOS_PAQUETE_*.md` en esta vuelta.
- Revisión final (2026-12-11): toda escritura es `IN OUT` (no `OUT`, §3.2), porque una escritura condicional que no
  ocurre dejaría el ítem en NULL; RETURN/GOTO/EXIT entre MESSAGE y RAISE descartan (`mensaje_sin_raise`). Si el
  procedimiento falla, los cambios previos a los ítems no vuelven (Forms los conservaba): lo dicen las skills.
