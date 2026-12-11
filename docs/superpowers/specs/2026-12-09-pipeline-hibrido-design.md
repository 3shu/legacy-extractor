# Diseño — Pipeline híbrido de migración (generación determinista + catálogo de patrones + IA para el residuo)

Fecha: 2026-12-09. Estado: **propuesta para revisión de Mario**. No se ha implementado ni reestructurado código.
Relacionado: `context.md` (§2, §4, §6), `docs/superpowers/specs/2026-12-05-migracion-apex-design.md`,
`docs/superpowers/specs/2026-12-06-migracion-react-design.md`, skills `migrar-apex` y `migrar-react`.

## 1. Resumen

Se recomienda agregar al extractor **tres fases deterministas nuevas** (`clasificar`, `planificar`, `generar`),
una fase de **verificación** y un **bucle de aprendizaje**, sin tocar las fases existentes (`convertir`,
`analizar`). Las skills de IA actuales (`migrar-react`, `migrar-apex`) pasan a trabajar solo sobre lo que el
generador no reconoció.

```
convertir ─► analizar ─► clasificar ─► planificar ─► generar ─► completar (IA) ─► verificar ─► revisión humana
 (existe)     (existe)    (nuevo)       (nuevo)       (nuevo)    (skills, existe)   (nuevo +     (sombra +
                              ▲                                                        cobertura)   navegador)
                              └──────────────── aprender (candidatos → catálogo, con aprobación humana) ◄──┘
```

Principio rector: **todo lo que entra al código generado sale de un patrón verificado o de metadatos del modelo**.
Lo que no encaja en un patrón no se adivina: se marca para IA o revisión humana, con su contexto empaquetado.

## 2. Evidencia medida en los fuentes reales (preliminar)

> **Actualización 2026-12-09 (medición con XML de frmf2xml, paso 12a).** Con el XML oficial de La Regional
> (537 formularios del alcance aprobado, código heredado contado una sola vez, en el módulo padre): 23.078
> triggers con código propio o del padre (219.554 líneas) y 3.534 unidades de programa (116.047 líneas). Las 60
> formas más frecuentes cubren el 54,6 % de los triggers y el 20,8 % de las líneas: lo repetido es corto (16,4
> líneas por trigger en promedio frente a 7,9 en las formas repetidas). Detalle en
> `2026-12-09-medicion-patrones-la-regional.md`. Resultado del primer catálogo (paso 12b) en §12. Las cifras de
> abajo, del lector binario, quedan como referencia histórica.

Para no diseñar a ciegas, se midió la repetición de triggers en los `.fmb` disponibles con el lector binario
existente (`extractors/ros.py`) y el lexer (`plsql/lexer.py`), mediante un script temporal fuera del repositorio.
Cada trigger se normalizó a su **forma**: identificadores → `ID`, binds → `:B`, literales → `'S'`/`N`, conservando
palabras clave SQL/PL-SQL y built-ins de Forms.

| Medida | Valor |
|---|---|
| Formularios con triggers leídos | 446 (443 La Regional + 3 Pirámide) |
| Triggers leídos | 20.220 (19.627 LR + 593 Pirámide) |
| Líneas de código en triggers | 159.027 |
| Formas distintas | 4.743 |
| Triggers cuya forma aparece en ≥ 2 formularios | 16.047 (**79,4 %** de los triggers; 59 % de las líneas) |
| Triggers cuya forma aparece en ≥ 10 formularios | 12.394 (61,3 %) |
| Formas compartidas entre La Regional y Pirámide | 132 formas, 7.972 triggers |
| Triggers de Pirámide con una forma ya vista en La Regional | **364 de 593 (61 %)** |

Clasificación aproximada por familia (reglas heurísticas del script, no del catálogo final):

| Familia | Triggers | % | Líneas |
|---|---:|---:|---:|
| Tecla desactivada (`NULL;`) | 3.059 | 15,1 | 7.610 |
| Botón de navegación o acción simple | 2.261 | 11,2 | 5.259 |
| Tecla = un built-in (`DO_KEY`, `NEXT_ITEM`…) | 1.140 | 5,6 | 1.694 |
| `KEY-LISTVAL` estándar | 1.004 | 5,0 | 1.299 |
| Manejo de mensajes y errores (`ON-ERROR`, `ON-MESSAGE`) | 576 | 2,8 | 10.283 |
| `POST-QUERY` que llena descripciones | 493 | 2,4 | 9.080 |
| `WHEN-VALIDATE-ITEM` sin SQL + error | 443 | 2,2 | 4.536 |
| Relaciones generadas por Forms | 431 | 2,1 | 13.999 |
| `WHEN-VALIDATE-ITEM` con lookup + error | 164 | 0,8 | 3.913 |
| `PRE-INSERT` con secuencia / MAX+1 / auditoría | 71 | 0,4 | 1.002 |
| **Sin familia (lógica propia)** | **10.578** | **52,3** | **100.352 (63 %)** |

Conclusiones:

1. **El catálogo por firma es viable y generaliza entre clientes**: el 61 % de los triggers de Pirámide ya tiene
   una forma idéntica en La Regional (ambos Acsel/x). Esto respalda la capa `patrones/acselx/`.
2. **Por cantidad, la mayoría de los triggers es repetitiva; por volumen, no.** El 63 % de las líneas es lógica
   propia. El objetivo realista es eliminar el trabajo mecánico (aprox. la mitad de los triggers) y concentrar la
   IA y a las personas en la lógica de negocio, no eliminarlas.
3. Muchas formas repetidas llaman a rutinas comunes (`ID(...)` en la forma normalizada): la equivalencia de esas
   rutinas (librerías `.pll` y paquetes Acsel/x) debe resolverse en la **configuración por cliente**.

**Limitaciones de la medición** (por eso es preliminar):

- La Regional es Forms 10g; el lector binario tiene confianza baja en esa versión. **191 de 641 `.fmb` no
  devolvieron triggers** con el lector binario. Antes de calibrar hay que ejecutar `convertir` (frmf2xml) en la VM.
- Las familias se detectaron con expresiones regulares sobre la forma; el catálogo real usará plantillas de
  tokens con capturas (§5.2), más estrictas.
- No se incluyen unidades de programa, librerías `.pll` ni reportes.

## 3. Opciones evaluadas

| Opción | Descripción | Ventajas | Desventajas | Cuándo elegirla |
|---|---|---|---|---|
| **A. Híbrido con catálogo por firma + plan neutral (recomendada)** | Clasificar triggers por firma, generar desde metadatos y patrones, IA solo para el residuo | Determinista y repetible; reduce costo de IA; mejora con cada cliente; trazable | Requiere construir y mantener el catálogo; inversión inicial (§9) | Migración de muchos formularios parecidos (caso Acsel/x) |
| B. Solo skills de IA por formulario (estado actual) | La IA migra cada formulario completo | Sin desarrollo adicional | Costo y variación por formulario; el mismo trigger se resuelve 300 veces; difícil de auditar | Pocos formularios o un piloto |
| C. Transpilador completo PL/SQL de Forms → TypeScript/APEX | Gramática completa y traducción automática de todo | Cobertura teórica total | Enorme; ANTLR ya se descartó (`context.md` §6); la lógica propia no se traduce bien de forma literal | No se recomienda |

## 4. Fases del pipeline

| # | Fase | Tipo | Entrada | Salida | Comando |
|---|---|---|---|---|---|
| 0 | convertir | determinista (VM) | `clientes/<c>/fuentes/` | `clientes/<c>/convertidos/` | `lx convertir` (existe) |
| 1 | analizar | determinista | `convertidos/` + instantánea BD | `salida/modelo/`, `grafo/`, `docs/`, `migracion/`, `informes/` | `lx todo` (existe) |
| 2 | clasificar | determinista | `salida/modelo/` + catálogo + config del cliente | `salida/clasificacion/` | `lx clasificar` (nuevo) |
| 3 | planificar | determinista | modelo + clasificación + config | `salida/plan/<FORM>.json` (neutral al destino) | `lx planificar` (nuevo) |
| 4 | generar | determinista | plan + plantillas del destino | `clientes/<c>/<destino>/<MOD>/generado/` + `TAREAS_IA.json` + `TRAZABILIDAD.md` prellenada | `lx generar` (nuevo) |
| 5 | completar | **IA** + persona | `TAREAS_IA.json` | `clientes/<c>/<destino>/<MOD>/manual/` + `PATRONES_NUEVOS.md` | skills `migrar-react` / `migrar-apex` (adaptadas) |
| 6 | verificar | determinista + sombra | modelo + XML + código generado | `VERIFICACION.md`, cobertura, sombra | `lx verificar` (nuevo), `lx cobertura` (existe), sombra (existe) |
| 7 | revisión humana | **persona** | aplicación levantada + `PRUEBAS.md` | estado final en `TRAZABILIDAD.md` | navegador (como hoy) |
| 8 | aprender | determinista + **aprobación humana** | clasificaciones y `PATRONES_NUEVOS.md` de todos los clientes | `patrones/candidatos/` → catálogo | `lx patrones proponer` / `promover` (nuevo) |

Todas las fases nuevas cumplen las reglas de `context.md` §2: sin IA, sin red, idempotentes, sin marcas de tiempo
en la salida, un archivo con error no detiene la ejecución y lo no reconocido se marca con su razón.

### 4.1 Fase 2 — clasificar

Por cada formulario, recorre triggers y unidades de programa del modelo y asigna a cada uno:

- `patron`: id y versión del patrón reconocido, con los **parámetros capturados** (tabla, columnas, ítems, mensaje), o
- `no_reconocido` con la razón (`sin_patron`, `patron_parcial: <id> falla en token N`, `usa_builtin_alto_riesgo: X`).

Además asigna un **arquetipo** al formulario y a cada bloque, solo desde metadatos:

| Arquetipo | Regla (metadatos del modelo) |
|---|---|
| CRUD de tabla | Bloque con `fuente_datos.tipo = tabla`, DML permitido, sin relaciones |
| Maestro-detalle | `Relacion` entre bloques de tabla |
| Consulta | Bloque de tabla con `permite_insercion/actualizacion/borrado = false` |
| Parámetros + proceso | Bloque de control con botón que llama a una rutina de BD |
| Lanzador de reporte | `RUN_PRODUCT` / `RUN_REPORT_OBJECT` / `objetos_reporte` |
| Mixto / otro | El resto: va completo a IA o revisión |

Salidas:

- `salida/clasificacion/<FORM>.json`: id del trigger (el mismo que usa `cobertura`) → patrón o razón.
- `salida/clasificacion/RESUMEN.md` y `resumen.json`: % de triggers y líneas reconocidos por módulo, formas no
  reconocidas más frecuentes (las candidatas a nuevo patrón) y horas estimadas por vía (generado, IA, manual).

Esto también permite **calibrar `estimacion.yaml`** con datos reales: un formulario 80 % reconocido no cuesta lo
mismo que uno 20 % reconocido aunque tenga la misma complejidad.

### 4.2 Fase 3 — planificar (representación intermedia neutral)

`salida/plan/<FORM>.json` describe **qué** debe hacer la pantalla, sin decir **cómo** en APEX o React:

```json
{
  "formato_plan": "1",
  "formulario": "MANTPOL",
  "pantallas": [{
    "id": "POLIZA", "arquetipo": "crud_tabla", "tabla": "POLIZA",
    "campos": [{"item": "POLIZA.CODRAMO", "columna": "CODRAMO", "tipo": "texto", "longitud": 4,
                "obligatorio": true, "lov": "LOV_RAMO", "etiqueta": "Ramo"}],
    "lookups": [{"origen": "POST-QUERY@POLIZA", "patron": "lookup_descripcion@1",
                 "tabla": "RAMO", "clave": {"CODRAMO": "POLIZA.CODRAMO"}, "destino": {"DESCRAMO": "POLIZA.DESCRAMO"}}],
    "validaciones": [], "acciones": [], "pendientes_ia": ["POLIZA.NUMPOL/WHEN-VALIDATE-ITEM"]
  }]
}
```

(Ejemplo ilustrativo: nombres de tabla y columnas inventados.)

Ventaja principal: **APEX y React comparten clasificación y plan**; solo cambia el emisor. Agregar un destino
nuevo no toca el catálogo.

### 4.3 Fase 4 — generar

Un emisor por destino (`react`, `apex`) con plantillas jinja2 (dependencia ya aprobada). Reglas:

- **Separación generado / manual** (patrón *generation gap*): `generado/` se borra y reescribe en cada ejecución
  y nunca se edita a mano; la lógica de IA o humana va en `manual/` y se conecta por puntos de extensión
  (p. ej. `rules.ts` que importa del generado, o procesos APEX con nombre reservado). Así se puede regenerar
  cuando el catálogo mejora sin perder trabajo.
- Cada fragmento generado lleva `// Generado: <patrón>@<versión> · Origen: <id del trigger>` (o `-- ...` en SQL),
  coherente con la regla de origen de las skills.
- `TRAZABILIDAD.md` se crea prellenada: filas `generado (<patrón>)` y filas `pendiente-ia` / `pendiente-humano`.
  `lx cobertura` sigue siendo el control de que no falta ningún id.
- `TAREAS_IA.json`: un paquete por trigger no reconocido, con su código, el bloque e ítems que usa, tablas y
  columnas reales (BD), firmas de las rutinas que invoca, y el archivo de `manual/` donde debe quedar el
  resultado. La IA ya no necesita leer el formulario completo.

### 4.4 Fase 5 — completar (IA)

Las skills `migrar-react` y `migrar-apex` se adaptan para:

1. Leer `TAREAS_IA.json` en lugar de recorrer todo el formulario.
2. Escribir solo en `manual/` y en las filas `pendiente-ia` de `TRAZABILIDAD.md`.
3. Registrar cada solución en `PATRONES_NUEVOS.md` (ya existe en formstoreact) **y** en
   `aprendizaje/resueltos.jsonl` con la forma normalizada del trigger, para que la fase 8 detecte repeticiones.

Una persona sustituye a la IA cuando la tarea está marcada `pendiente-humano` (alto riesgo: `HOST`, OLE,
WebUtil, SQL dinámico, transacciones multibloque; ya los detecta `analysis/riesgos.py`).

### 4.5 Fase 6 — verificar

Tres niveles, del más barato al más caro:

1. **Estructural (nuevo, `lx verificar`)**: compara el modelo extraído del XML original con lo generado:
   cada bloque, ítem de base de datos, LOV, obligatoriedad, longitud, tipo, máscara, valores de lista y relación
   del modelo debe aparecer en el plan y en el código generado con las mismas restricciones. Salida
   `VERIFICACION.md` con diferencias; código de salida 0/1 como `cobertura`.
2. **Cobertura (existe)**: `lx cobertura` → `Faltan (0)` y `Sobran (0)`.
3. **Comportamiento (existe)**: modo sombra (`sombra/lx_sombra.py`), 0 diferencias, y recorrido en el navegador
   contra el Forms de la VM.

Para que el nivel 1 sea posible, el emisor escribe junto al código un `manifiesto_generado.json` (qué generó y
con qué restricciones), en lugar de volver a analizar TypeScript o APEXlang.

### 4.6 Fase 8 — aprender

- `lx patrones proponer --salidas clientes/*/salida`: agrupa los triggers no reconocidos por forma normalizada
  (como en §2) y lista candidatos ordenados por *formularios afectados × líneas*, indicando en cuántos clientes
  aparecen. También cruza `aprendizaje/resueltos.jsonl`: si la IA resolvió la misma forma 3 o más veces, se
  propone como patrón con sus soluciones como ejemplos.
- Una persona escribe (o pide a la IA que redacte) la plantilla del patrón y su caso de prueba; **solo pasa al
  catálogo con aprobación humana y pruebas en verde** (`lx patrones promover <id>`).
- Al promover, se elige la capa: `base/` (cualquier Forms), `acselx/` (familia Acsel/x) o el cliente.

## 5. Catálogo de patrones

### 5.1 Capas

| Capa | Ubicación | Contenido | En git |
|---|---|---|---|
| Base | `patrones/base/` | Forms genérico (teclas, navegación, LOV, `POST-QUERY` lookup, secuencias) | Sí |
| Familia | `patrones/acselx/` | Patrones de Acsel/x vistos en ≥ 2 clientes, sin nombres de cliente | Sí |
| Cliente | `clientes/<c>/config/patrones/` | Patrones propios del cliente | No (carpeta de cliente) |

Orden de búsqueda: cliente → familia → base. La configuración del cliente puede desactivar un patrón por id.

### 5.2 Formato de un patrón (YAML)

```yaml
id: lookup_descripcion
version: 1
estado: verificado            # candidato | verificado | obsoleto
descripcion: POST-QUERY que llena una descripción desde otra tabla por clave
aplica_a: {triggers: [POST-QUERY, WHEN-VALIDATE-ITEM], nivel: [bloque, item]}
firma: |                      # plantilla de tokens; {x} captura un token, {x*} una lista
  SELECT {col_desc} INTO :{blq}.{item_desc}
  FROM {tabla} WHERE {col_clave} = :{blq2}.{item_clave} ;
opcional:
  - EXCEPTION WHEN NO_DATA_FOUND THEN {manejo:NULL|asignar_nulo|mensaje} ;
restricciones:                # se comprueban contra el modelo y la BD
  - tabla_existe: "{tabla}"
  - item_no_base_datos: "{blq}.{item_desc}"
destinos:
  react: {plantilla: react/lookup_descripcion.ts.j2, equivalencia: "Columna calculada en la consulta"}
  apex:  {plantilla: apex/lookup_descripcion.apx.j2, equivalencia: "Columna con subconsulta / LOV de solo lectura"}
pruebas: patrones/pruebas/lookup_descripcion/   # casos sintéticos: entrada.pls + esperado por destino
evidencia: {clientes: 2, formularios: 0}         # la llena `proponer`; solo cifras, nunca código del cliente
```

Coincidencia estricta: **todo token del trigger debe quedar cubierto** por la firma o por un bloque opcional
declarado. Un token sobrante convierte el resultado en `no_reconocido (patron_parcial)`. Esto evita falsos
positivos (el riesgo principal del enfoque, §8). Se reutiliza el lexer propio; no se usan expresiones
regulares sobre el texto.

### 5.3 Primer lote propuesto (según §2)

1. Tecla desactivada (`NULL;`) → no se genera nada; fila `no migrado: tecla desactivada`.
2. Tecla = un built-in (`DO_KEY`, `NEXT_ITEM`, `LIST_VALUES`…) → comportamiento estándar del destino.
3. `KEY-NEXT-ITEM` con `IF :B IS NULL THEN LIST_VALUES/DO_KEY ELSE NEXT_ITEM`.
4. Botón de navegación (`FIRST_RECORD`, `LAST_RECORD`, `GO_BLOCK`, `HIDE_WINDOW`) → paginación estándar o
   navegación (convención ya decidida en `migrar-react`).
5. `POST-QUERY` lookup de descripción.
6. `WHEN-VALIDATE-ITEM` con lookup/existencia + `FORM_TRIGGER_FAILURE`.
7. `WHEN-VALIDATE-ITEM` sin SQL (rango, formato) + error.
8. `PRE-INSERT` con secuencia, MAX+1 y auditoría usuario/fecha.
9. `ON-ERROR` / `ON-MESSAGE` estándar de Acsel/x (formas idénticas en 341 y 135 formularios).
10. Triggers de relación generados por Forms (`ON-POPULATE-DETAILS`, `ON-CHECK-DELETE-MASTER`, `ON-CLEAR-DETAILS`).

## 6. Configuración por cliente

`clientes/<c>/config/` (fuera de git, como todo `clientes/`):

```
cliente.yaml         nombre, versión de Forms, esquemas, destino, juego de caracteres
convenciones.yaml    prefijos/sufijos de bloques e ítems (p. ej. DESC_* = descripción), nombres de destino
librerias.yaml       rutina de .pll o paquete Acsel/x → acción: invocar_bd | patron:<id> | ignorar_ui | manual
patrones/            patrones propios del cliente (misma sintaxis)
desactivar.yaml      ids de patrón que no aplican a este cliente
```

Ejemplo de `librerias.yaml`:

```yaml
rutinas:
  PKG_MENSAJES.MOSTRAR:  {accion: patron, patron: mensaje_estandar}
  LIB_UTIL.HABILITA_BOTONES: {accion: ignorar_ui, razon: "solo cambia propiedades visuales"}
  PR_POLIZA.VALIDA_VIGENCIA: {accion: invocar_bd}
```

(Nombres ilustrativos.) El generador no contiene nada específico de un cliente; todo pasa por aquí. Una
configuración inválida detiene la ejecución antes de procesar, como `--modulos` hoy.

## 7. Extracción de PL/SQL a paquetes de BD

**Recomendación:** hacerlo de forma selectiva y determinista para la lógica que solo usa datos.

- **Candidatos**: triggers y unidades de programa cuyos hallazgos son solo `consulta`, `transaccion`, `llamada` a
  BD y `referencia_item`, sin built-ins de interfaz ni navegación. El analizador ya produce esos hallazgos.
- **Firma derivada**: cada `:BLOQUE.ITEM` leído → parámetro `IN`; escrito → `OUT`; leído y escrito → `IN OUT`
  (el analizador ya distingue lectura y escritura; los casos dudosos van a revisión).
- **Salida**: `<destino>/<MOD>/sql/<MOD>_<FORM>_PKG.pks/.pkb` generados, con `-- Origen:` por procedimiento.
  APEX y React invocan el mismo paquete, lo que encaja con el principio "la BD es la fuente de verdad" de las
  skills y con la sombra (que ya compara contra lo que vive en la BD).

Ventajas: una sola implementación para ambos destinos; la sombra compara contra el código original casi
literal; menos código TypeScript que mantener.

Riesgos: crear objetos en el esquema del cliente requiere aprobación del DBA y del cliente (implicación
contractual y de control de cambios); semántica de transacción distinta (Forms confirma en `COMMIT_FORM`, la API
por petición); más viajes a la BD si se extrae lógica muy fina; variables de paquete con estado por sesión
(`estado_paquete`, ya marcado como riesgo). Alternativa cuando el cliente no permite objetos nuevos:
reimplementar en `rules.ts` / procesos APEX, como hoy.

## 8. Riesgos del diseño y mitigación

| Riesgo | Mitigación |
|---|---|
| Falsos positivos: un patrón coincide pero el comportamiento difiere | Coincidencia estricta de todos los tokens; restricciones contra modelo y BD; verificación estructural + sombra |
| Catálogo difícil de mantener | Cada patrón con versión y casos de prueba; `proponer` prioriza por impacto; solo se promueve lo que se repite |
| Regenerar destruye trabajo manual | Separación `generado/` / `manual/`; `generado/` nunca se edita |
| Fuga de código del cliente al repositorio | Patrones abstractos; pruebas sintéticas; `evidencia` solo con cifras; capa de cliente fuera de git (prueba automática como `test_informes_sin_codigo_fuente`) |
| Lector binario poco fiable en 10g (191 `.fmb` sin triggers) | `convertir` con frmf2xml obligatorio antes de clasificar; el binario solo como respaldo |
| Expectativa excesiva de automatización | Medir por líneas y no solo por triggers; informar las tres vías (generado, IA, manual) en el resumen |

## 9. Estructura de carpetas propuesta

Repositorio (solo lo nuevo se marca con `+`):

```
legacy-extractor/
+ patrones/
+   base/<familia>/<id>.yaml
+   acselx/<familia>/<id>.yaml
+   candidatos/                 propuestas pendientes de aprobación
+   pruebas/<id>/               entrada.pls, contexto.json, esperado/{react,apex}/
  src/legacy_extractor/
+   patrones/                   firma.py (plantillas de tokens), catalogo.py (carga y capas), clasificar.py
+   generacion/                 plan.py, generar.py, verificar.py, plsql_paquete.py
+     emisores/                 react.py, apex.py
+     plantillas/{react,apex}/  *.j2
  apex/, react/                 sin cambios (referencia y plantillas de app)
  .claude/skills/               migrar-react y migrar-apex: adaptadas a TAREAS_IA.json (§4.4)
  tests/                        test_firma, test_clasificar, test_generar, test_verificar, test_patrones (catálogo)
```

Cliente:

```
clientes/<c>/
  fuentes/ convertidos/                      (existe)
+ config/                                    cliente.yaml, convenciones.yaml, librerias.yaml, patrones/
  salida/                                    (existe) modelo/, grafo/, docs/, migracion/, informes/
+   clasificacion/                           <FORM>.json, RESUMEN.md, resumen.json
+   plan/                                    <FORM>.json
  <destino>/                                 react/ o apex/ (existe)
    aplicacion/                              (existe)
    <MOD>/
+     generado/                              se reescribe en cada ejecución
+     manual/                                IA y personas
+     sql/                                   paquetes extraídos (§7)
+     TAREAS_IA.json  VERIFICACION.md  manifiesto_generado.json
      TRAZABILIDAD.md PRUEBAS.md PENDIENTES.md   (existen; TRAZABILIDAD pasa a prellenarse)
+ aprendizaje/resueltos.jsonl
```

## 10. Dónde entra la IA y dónde la persona

| Momento | IA | Persona |
|---|---|---|
| Clasificar, planificar, generar, verificar estructural | No | Revisa `RESUMEN.md` y decide alcance del piloto |
| Triggers `pendiente-ia` | Sí (skill, con `TAREAS_IA.json`) | Revisa el diff |
| Triggers `pendiente-humano` (alto riesgo) | Opcional, como borrador | Sí |
| Sombra con diferencias tras 3 ciclos | No | Sí (como hoy) |
| Nuevo patrón | Puede redactar la plantilla | **Aprueba y promueve** |
| Prueba final en navegador | Recorre `PRUEBAS.md` | Confirma |

## 11. Plan de implementación por pasos (cada paso con aprobación, como el resto del proyecto)

| Paso | Contenido | Criterio de cierre |
|---|---|---|
| 12a | `convertir` de La Regional en la VM + `todo` | Modelo sin errores críticos; cifras de §2 recalculadas desde XML |
| 12b | Motor de firmas + catálogo base con el lote de §5.3 + `clasificar` + `RESUMEN.md` | Pruebas de cada patrón; % reconocido por cliente (LR y Pirámide) |
| 12c | `planificar` + emisor de **un** destino para CRUD de tabla y lookups + `TAREAS_IA.json` | Un módulo pequeño de La Regional generado, `cobertura` en 0/0 |
| 12d | `verificar` estructural + adaptación de la skill del destino | `VERIFICACION.md` sin diferencias; sombra en 0 |
| 12e | Extracción a paquete (§7) | Paquete compila en `lx-oracle`; sombra en 0 |
| 12f | `patrones proponer/promover` + segundo destino | Un patrón nuevo promovido desde un caso real |

Estimación preliminar sin calibrar: 12b y 12c son los pasos de mayor esfuerzo. Se recomienda cerrar 12a y 12b
antes de comprometer cifras, porque el porcentaje real reconocido define el retorno de todo lo demás.

## 12. Decisiones de Mario (2026-12-09)

1. **Enfoque A:** se sigue el orden de pasos de §11 (12a cerrado; 12b es este paso).
2. **Clientes de calibración:** se convierten La Regional y Pirámide. La Regional está convertida (paso 12a);
   Pirámide queda pendiente hasta actualizar la VM a Forms 12.2.1.19 (sus `.fmb` se guardaron con esa versión y
   frmf2xml 12.2.1.4 no los abre). Mientras tanto el 12b se mide solo con La Regional.
3. **Primer destino del generador:** React + NestJS.
4. **Extracción a paquetes de BD** (§7): se recomienda al cliente desde el inicio mover la lógica de datos a
   paquetes nuevos de BD.
5. **Capa `acselx/`:** en este repositorio, en `patrones/acselx/` (plantillas abstractas, sin código de clientes).
6. **Reportes `.rdf`:** se dejan para más adelante (sin rwconverter en la VM).

### 12.1 Resultado del paso 12b en La Regional (primer catálogo: 34 patrones, base 21 + acselx 13)

Triggers con código propio: 20.432; reconocidos 68,2 % (mecánicos 9.449, delegación 4.492), 32,9 % de las
líneas. Unidades de programa: 3.521; reconocidas 52,0 %, 37,6 % de las líneas. Lo reconocido es casi todo
corto: el código que queda para la persona o la IA es el largo (formas no reconocidas en
`<salida>/clasificacion/RESUMEN.md`). "Delegación" = el trigger solo llama rutinas: se genera la llamada, pero la
lógica está en la rutina (unidad, librería o paquete), que se clasifica aparte.

### 12.2 Resultado del paso 12c (piloto FIANZAS de La Regional, React + NestJS)

Módulo elegido: FIANZAS, pequeño (4 formularios) y con los tres arquetipos que el emisor cubre: crud_tabla
(FIRMFIAN), maestro_detalle (PLANFIAN, CONTFIAN) y mixto (HOJAFIAN, 7 bloques); además trae WebUtil (CONTFIAN),
que ejercita el camino a decisión humana.

| Formulario | Ids | Generado | Pendiente IA | Pendiente humano |
|---|---:|---:|---:|---:|
| CONTFIAN | 120 | 50,8 % | 30,8 % | 18,3 % (WebUtil) |
| FIRMFIAN | 65 | 73,8 % | 26,2 % | 0 % |
| HOJAFIAN | 181 | 66,3 % | 33,1 % | 0,6 % (reporte) |
| PLANFIAN | 89 | 80,9 % | 19,1 % | 0 % |
| Total | 455 | 66,2 % | 28,8 % | 5,1 % |

Diferencias con §4.2/§4.3: los lookups guardan el PL/SQL original con binds renombrados (no tabla/clave/destino);
`validaciones`/`acciones` no se planifican todavía (van a `TAREAS_IA.json`); la trazabilidad generada es por
formulario (`TRAZABILIDAD_<FORM>.md`) y la del módulo sigue siendo la de la skill.
