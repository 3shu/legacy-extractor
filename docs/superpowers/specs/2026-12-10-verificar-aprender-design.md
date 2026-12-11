# Diseño — Fases `verificar` y `aprender` (pasos 12d y 12f)

Fecha: 2026-12-10. Rama `paso-12c`. Parte de `docs/superpowers/specs/2026-12-09-pipeline-hibrido-design.md`
(§4.5, §4.6 y §11). Aprobado por Mario el 2026-12-10, con la opción A para `proponer` y sin la comparación de
restricciones.

## 1. Intención

Cerrar el ciclo del pipeline híbrido:

- **verificar**: una comprobación mecánica (determinista, sin IA ni red) de que un módulo generado y completado
  cubre su plan. Sustituye a la revisión a ojo de `cobertura`, `TAREAS_IA.json` y los comentarios `Origen:`, y
  deja una prueba que se puede repetir en cada cambio.
- **aprender**: convertir lo resuelto a mano (por la IA o una persona) en patrones del catálogo, para que el
  siguiente módulo o cliente lo genere sin trabajo manual. Solo entra al catálogo con aprobación humana.

Criterios de cierre:

- 12d: `verificar` ejecutado sobre FIANZAS (React) y formstoreact (APEX), con las diferencias reales a la vista.
- 12f: un patrón nuevo promovido desde un caso real de FIANZAS (o formstoreact) que `clasificar` reconoce en
  La Regional.

## 2. Objetivos, no objetivos y antiobjetivos

Objetivos: los dos subcomandos y el ciclo `proponer` → revisión humana → `promover` → `clasificar`.

No objetivos:

- La comparación de restricciones del §4.5 nivel 1 (longitud, máscara, obligatoriedad del modelo frente a lo
  generado). Lo generado sale del plan por construcción; solo serviría si alguien edita `generado/` a mano.
- Ejecutar el modo sombra o el navegador: `verificar` solo lee los resultados de la sombra.
- `aprendizaje/resueltos.jsonl` escrito por las skills (§4.4 del diseño base). Puede añadirse después como
  segunda fuente de `proponer`.
- Generalizar firmas de forma automática. La firma del candidato reconoce exactamente la forma vista; una
  persona puede ampliarla antes de promover.

Antiobjetivos (fracaso aunque funcione):

- Que código, nombres de tablas, mensajes o nombres de triggers propios del cliente acaben en `patrones/`
  (se versiona en git).
- Que `verificar` dé 0 diferencias sin haber comparado nada (por ejemplo, porque falta un archivo). Un archivo
  esperado que no existe es una diferencia.
- Que un patrón entre al catálogo sin pruebas en verde.

## 3. Restricciones

Las de `context.md` §2: determinista, sin red, sin dependencias nuevas, mensajes en español, salida idempotente
(sin marcas de tiempo), nunca inventar. Las carpetas de clientes no van en git.

## 4. Enfoques considerados

Para el origen de los candidatos de `proponer`:

- **A (elegido):** filas resueltas a mano en `<dir>/<MÓDULO>/TRAZABILIDAD_<FORM>.md`, cruzadas con las formas
  no reconocidas de todo el cliente (`<salida>/clasificacion/` + `<salida>/modelo/`). Aprovecha lo que ya
  resolvió una persona o la IA y mide cuánto rendiría en todo el cliente.
- **B:** solo `resueltos.jsonl` escrito por las skills. Hoy no existe ninguno, así que no permitiría cerrar el
  paso.
- **C:** las formas no reconocidas más frecuentes, sin mirar lo resuelto. Ya lo muestra `RESUMEN.md` y no
  aprovecha ninguna solución.

La regla del §4.6 ("la IA resolvió la misma forma 3 o más veces") no se usa: con 4 formularios no da ningún
candidato.

## 5. `verificar`

```
legacy-extractor verificar <salida> <MÓDULO> --destino react|apex --destino-dir clientes/<c>/<destino> [--build]
```

Entradas:

- `<dir>/<MÓDULO>/generado/manifiesto_generado.json`: formularios del módulo, archivos y páginas.
- `<dir>/<MÓDULO>/generado/TAREAS_IA.json`.
- `<dir>/<MÓDULO>/generado/TRAZABILIDAD_<FORM>.md`: la trazabilidad completa (generar ya mezcla las filas a
  mano).
- `<dir>/<MÓDULO>/TRAZABILIDAD_<FORM>.md` (filas a mano). En APEX también vale el `TRAZABILIDAD.md` antiguo
  del módulo.
- `<salida>/modelo/formulario/<FORM>.json` (y `menu/` si el artefacto es un menú) para la cobertura.
- `RESULTADOS_SOMBRA_<FORM>.md`, buscado en `<dir>/<MÓDULO>/` y debajo.

Comprobaciones por formulario. Cada fallo es una diferencia, con su id o ruta:

1. **Cobertura 0/0:** `cobertura.elementos` + `cobertura.comparar` sobre la trazabilidad completa. Faltan y
   sobran son diferencias.
2. **Tareas cerradas:** ninguna tarea de ese formulario en `TAREAS_IA.json`, y ninguna fila de la trazabilidad
   completa en `pendiente-ia`.
3. **Pendientes humanos:** cada fila en `pendiente-humano` de la trazabilidad completa es una diferencia
   (decisión de Mario, 2026-12-10: «0 diferencias» significa «terminado»). También se listan aparte.
4. **Archivos del manifiesto:** cada entrada de `archivos` existe bajo `<dir>/aplicacion/`. En APEX también
   existe `paquete_manual` bajo `<dir>/`.
5. **Filas resueltas a mano** (estado `migrado` en el archivo a mano):
   - si la celda Destino contiene `manual`, el id aparece en una línea `Origen:` de algún archivo de
     `manual/` (React: `api/src/<mod>/manual/<form>/`, `web/src/features/<mod>/manual/<form>/`) o del
     `*_manual_pkg.sql` (APEX). Una línea `Origen:` puede llevar varios ids (se toman todos los que tengan la
     forma `TIPO:...`);
   - toda ruta entre comillas invertidas que contenga `/` y no contenga `...` existe bajo `<dir>/aplicacion/`
     o `<dir>/`.
6. **Filas `no migrado`:** la celda Destino no está vacía (lleva la razón).
7. **Sombra:** si hay `RESULTADOS_SOMBRA_<FORM>.md`, se lee la línea
   `Comparaciones: X · diferencias: Y · no cubre: Z`; Y > 0 es diferencia. Si falta: «sin sombra», que se
   informa pero no cuenta como diferencia.

Comprobaciones del módulo:

- APEX: `apex validate` sobre `<dir>/aplicacion` si `LX_SQLCL` apunta a SQLcl (mismo modo que
  `test_generar_apex`); su fallo es diferencia. Sin SQLcl: «omitido».
- React: `npm run build` en `api/` y `web/` solo con `--build`; su fallo es diferencia. Sin `--build`: «omitido».

Salida, en `<dir>/<MÓDULO>/`:

- `VERIFICACION.json`: `{formato_verificacion, modulo, destino, formularios: {<FORM>: {comprobaciones,
  diferencias: [...], pendientes_humano: [...], sombra}}, modulo_comprobaciones, total_diferencias}`, ordenado y
  sin marcas de tiempo.
- `VERIFICACION.md`: tabla por formulario (comprobación, resultado) y la lista de diferencias.

Código de salida: 0 sin diferencias, 1 con diferencias, 2 si falta el manifiesto o el modelo (como `cobertura`).

Resultado esperado en los pilotos (por inspección, sin ejecutar):

- FIANZAS: faltan algunos `Origen:` (por ejemplo `BLOQUE:B04` en FIRMFIAN, que la trazabilidad atribuye a
  `web/.../manual`). Se corrigen en el piloto añadiendo los `Origen:`, sin aflojar la regla.
- formstoreact MOD_ORDERS: 31 tareas pendientes y sin trazabilidad a mano (las páginas a mano están en
  `apex_a_mano/`). Ese es el resultado correcto y queda en el informe.

## 6. `patrones proponer`

```
legacy-extractor patrones proponer <salida> --destino-dir clientes/<c>/<destino> [--catalogo patrones] [--cliente clientes/<c>/config]
```

1. Reúne los ids `migrado` de todos los `TRAZABILIDAD_<FORM>.md` a mano de `<dir>/*/` que sean triggers o
   unidades.
2. Con `<salida>/clasificacion/<FORM>.json`, se queda con los que están en `no_reconocido` (los demás ya los
   reconoce el catálogo o son heredados).
3. Calcula `firma.forma(codigo)` de cada uno (código desde `<salida>/modelo/`).
4. Recorre todo el modelo del cliente y cuenta, para esas formas, cuántos elementos `no_reconocido` la
   comparten: formularios, elementos, líneas y nombres de trigger.
5. Ordena por formularios × líneas (como `RESUMEN.md`) y escribe un candidato por forma.

Candidato en `patrones/candidatos/<cid>/`, con `cid = c_<8 primeros hex del sha256 de la forma>`:

- `<cid>.yaml`, con el formato del catálogo y `estado: candidato`:
  - `firma`: la forma convertida a plantilla. Cada `ID` pasa a `{iN}`, `:B` a `{bN:bind}`, `'S'` a
    `{sN:cadena}` y `N` a `{nN:numero}`, numerados por aparición. Los nombres son distintos aunque el original
    repita el identificador, igual que en `acselx_cambio_pestana`.
  - `aplica_a`: los nombres de trigger y niveles vistos, o los tipos de unidad. Solo se copian nombres de
    trigger estándar de Forms (prefijos `WHEN-`, `KEY-`, `PRE-`, `POST-`, `ON-`); si hay otros (triggers con
    nombre propio del cliente) se omiten y se avisa en `descripcion`.
  - `categoria: mecanico`, `version: 1`, `descripcion: PENDIENTE`, `destinos: {react: PENDIENTE, apex:
    PENDIENTE}`.
  - `evidencia: {formularios, elementos, lineas, resueltos_a_mano}`: solo cifras.
- `pruebas/entrada.pls`: código sintético generado desde la firma: `v1…` para identificadores, `'texto1'…` para
  cadenas, `1…` para números y `:b1.c1…` para binds (el formato de los casos actuales).
- `pruebas/esperado.json`: `{elemento, nivel, patron: "<cid>@1"}`.
- `LEEME.md` en `patrones/candidatos/` que explica el ciclo (una vez, no por candidato).

`proponer` borra y reescribe `patrones/candidatos/`. No toca el catálogo. Antes de escribir comprueba que cada
firma generada compila y que su `entrada.pls` coincide con ella; un candidato que falla se informa y se omite.

Imprime una tabla: candidato, forma (recortada), formularios, elementos, líneas y resueltos a mano.

## 7. `patrones promover`

```
legacy-extractor patrones promover <cid> --capa base|acselx [--grupo <carpeta>] [--catalogo patrones]
```

Ejecutar el comando es la aprobación humana. Antes, la persona edita en el candidato `id` (definitivo),
`descripcion`, `destinos`, `categoria` y, si quiere, la firma (ampliándola) y `entrada.pls` / `no_coincide.pls`.
El archivo y la carpeta pueden seguir con el nombre `<cid>`.

Comprobaciones (si falla una, no se mueve nada):

- el YAML carga con `catalogo.cargar_patron` (que pasa a aceptar la clave `evidencia`);
- no queda ningún `PENDIENTE` en `descripcion` ni en `destinos`;
- el caso de prueba pasa con la misma lógica de `tests/test_patrones.py` (buscando en todo el catálogo más el
  patrón nuevo, así se detecta que otro patrón lo pise);
- el catálogo resultante carga sin errores.

Al promover:

- `estado: verificado`, se quita `evidencia` (va al mensaje y al commit, no al catálogo);
- si el `id` ya existe en esa capa: reemplaza el archivo, `version` = anterior + 1, y sustituye
  `patrones/pruebas/<id>/`; si no, `version: 1`;
- escribe `patrones/<capa>/<grupo>/<id>.yaml` (`--grupo` por defecto: el grupo del patrón reemplazado, o
  `aprendidos`), mueve las pruebas a `patrones/pruebas/<id>/` (con `esperado.json` apuntando a `<id>@<version>`)
  y borra `patrones/candidatos/<cid>/`.

Después se ejecutan `pytest tests/test_patrones.py` y `clasificar` (lo indica el mensaje final; `promover` no
los lanza).

## 8. Piezas de código

- `src/legacy_extractor/verificar.py` (nuevo).
- `src/legacy_extractor/patrones/aprender.py` (nuevo): `proponer`, `promover`, `firma_desde_forma`,
  `entrada_sintetica`.
- `catalogo.py`: `evidencia` en `_CLAVES`.
- `cli.py`: subcomandos `verificar` y `patrones` (con `proponer` y `promover`).
- Pruebas: `tests/test_verificar.py` sobre el fixture de `tests/fixtures/generacion/` (generar, resolver a mano,
  romper cada regla y ver la diferencia) y `tests/test_aprender.py` (forma → firma → coincide; `proponer`
  sobre un fixture; `promover` en una copia temporal del catálogo; nada del cliente en los candidatos).
- Documentación: `docs/flujo-migracion.md`, `context.md` §6, §8 y §9, y CLAUDE.md.

## 9. Lo que queda al constructor

- Formato exacto de `VERIFICACION.md` y del resumen en consola.
- El nombre de grupo por defecto `aprendidos` y cómo se informan los candidatos omitidos.
- Qué candidato de FIANZAS se promueve: se elige con Mario a la vista de la tabla de `proponer`.

## 10. Resultado (2026-12-10)

- `verificar` FIANZAS: 32 diferencias, todas `pendiente-humano`; `npm run build` ok. formstoreact: `apex validate` ok;
  8/8/35 diferencias (trazabilidad antigua no incorporada y MOD_ORDERS sin resolver). Tras pasar la trazabilidad de
  CATEGORIES y CUSTOMERS a `TRAZABILIDAD_<FORM>.md`: 0/0/35.
- `proponer` FIANZAS: 18 candidatos, 17 de un solo formulario. Mario eligió la familia «ítems a NULL / CLEAR_BLOCK /
  GO_BLOCK», ampliada a mano: `limpiar_e_ir_a_bloque@1` en `base/aprendidos/`; `clasificar` La Regional reconoce
  7 triggers más (13.937 → 13.944).
