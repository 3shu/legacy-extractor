# Diseño — `generar --destino apex` y skills de migración sobre lo generado

Fecha: 2026-12-10. Estado: **propuesta para revisión de Mario**.
Relacionado: `docs/superpowers/specs/2026-12-09-pipeline-hibrido-design.md` (§11, pasos 12d y 12f),
`context.md` §6 «Planificar y generar», `docs/flujo-migracion.md`, `apex/referencia/convenciones.md`.

## 1. Intención

Cierra dos huecos del flujo (`docs/flujo-migracion.md`):

1. **React:** la skill `migrar-react` no usa lo que produce `generar`. Escribe todo desde el modelo, aunque con
   FIANZAS ya se demostró en la práctica el ciclo generar → tareas IA → `manual/` → generar (de 128 a 0 tareas).
2. **APEX:** no hay generador. `migrar-apex` escribe a mano todo el APEXlang, incluido lo mecánico (listado,
   modal, DML), que es justo lo que el generador hace de forma determinista en React.

**Por qué:** la IA solo debe trabajar sobre el residuo que los patrones no reconocen. Con dos destinos que
comparten `plan/`, el mismo análisis sirve para APEX y para React. Esto adelanta el "segundo destino" de 12f;
`verificar` y `aprender` quedan para después.

## 2. Objetivos, no objetivos, anti-objetivos

**Objetivos**
- `legacy-extractor generar <salida> <MÓDULO|FORM> --destino apex --destino-dir clientes/<c>/apex` genera, desde
  `plan/`, las páginas APEXlang de cada pantalla, la trazabilidad y `TAREAS_IA.json`, con la misma estructura que el
  destino React.
- Lo hecho a mano sobrevive a una nueva ejecución de `generar` (enfoque A, elegido por Mario).
- Las skills `migrar-react` y `migrar-apex` parten de `planificar` + `generar` y atienden solo `TAREAS_IA.json`.
- Piloto: formstoreact (CATEGORIES_FORM, CUSTOMERS_FORM): `apex validate` + `apex import` sin errores, `cobertura`
  0/0 y comportamiento equivalente al de las páginas migradas a mano (1000/1001 y 1100/1101).

**No objetivos**
- `verificar` y `aprender` (pasos 12d y 12f del diseño híbrido).
- Extracción a paquetes (12e) e Interactive Grid editable para bloques multirregistro: un bloque de varios
  registros también sale como listado + modal, igual que en React.
- Menú `.mmb`, reportes `.rdf` y FIANZAS en APEX (su esquema `CNFACSEL` no está en el workspace; queda como
  siguiente piloto).

**Anti-objetivos (aunque funcione, sería un fracaso)**
- Que `generar` borre o pise algo escrito a mano.
- Que un id de `cobertura` desaparezca: lo que el emisor APEX aún no sepa generar **baja a pendiente_ia** en su
  propia trazabilidad, nunca se omite.
- APEXlang inventado: cada construcción sale de una exportación real (`apex/referencia/apexlang/` o las páginas del
  piloto formstoreact) y se comprueba con `apex validate`.
- Salida no determinista: dos ejecuciones con el mismo `plan/` dan los mismos bytes.

## 3. Restricciones

- Reglas de `context.md` §2: determinista, sin IA ni red, en español, `SUPUESTO:` para lo no verificado y nada se da
  por hecho sin haberlo ejecutado.
- Convenciones de `apex/referencia/convenciones.md`: listado + modal, páginas en bloques de 100 por módulo en el orden
  de `modulos.yaml`, alias `<MOD>-<FORM>`, ítems `P<página>_<ITEM>`, `executionMappingIdentifier` único,
  `comments { comments: Origen: ... }` (APEXlang no admite `--`) e interfaz tal cual.
- Una página suelta no se importa: siempre se importa la carpeta `aplicacion/` completa (`apex/referencia/LEEME.md`).
- **SQLcl no está en la Mac** (se borró de `/Users/3shumac/Documents/apps/oracle/sqlcl`). Hay que volver a descargarlo
  (`sqlcl-latest.zip`) con aprobación de Mario antes de validar el piloto. Las pruebas de Python no dependen de SQLcl.
- Sin dependencias nuevas (jinja2 ya está aprobada).

## 4. Enfoques considerados

| | Lo escrito a mano vive en… | A favor | En contra |
|---|---|---|---|
| **A (elegido)** | Un paquete `<MOD>_<FORM>_MANUAL_PKG` que las páginas generadas llaman, más páginas manuales en un rango propio | Se puede regenerar siempre; es el mismo modelo que `reglas.ts` en React | El paquete necesita un contrato fijo de ganchos |
| B | La página generada misma, que `generar` crea solo si falta | Lo más simple | Tras la primera edición ya no se regenera, y se pierde la mejora del catálogo |
| C | Todo en la skill; `generar` solo hace trazabilidad y tareas | Casi sin código nuevo | Casi no ahorra trabajo frente a lo de hoy |

## 5. Diseño

### 5.1 React: skill sobre lo generado (sin código Python)

Se reescribe el «Flujo por formulario» de `.claude/skills/migrar-react/SKILL.md` y de
`react/GUIA_MIGRACION_REACT.md`, siguiendo lo que ya se hizo con FIANZAS (`context.md` §8, 12d):

1. `planificar <salida> --cliente clientes/<c>/config` y `generar <salida> <MÓDULO> --destino react ...`.
2. La IA lee `<MÓDULO>/generado/TAREAS_IA.json` y resuelve **solo** esas tareas: escribe código en
   `manual/<form>/reglas.ts` (api y web; ganchos de `context.md` §6) y una fila por id resuelto en
   `<MÓDULO>/TRAZABILIDAD_<FORM>.md` (estado `migrado`, `no migrado: <razón>` o `pendiente-humano: <razón>`).
3. Vuelve a ejecutar `generar`, que copia las filas a mano en `generado/TRAZABILIDAD_<FORM>.md` y las quita de las
   tareas, y repite hasta llegar a 0 tareas.
4. Cierre: `cobertura <FORM>.json <MÓDULO>/generado/TRAZABILIDAD_<FORM>.md` en 0/0, más los pasos actuales de
   sombra, navegador, `npm test` y `PENDIENTES.md`.

Nunca se editan archivos dentro de `generado/`. Si un patrón falta en el generador, se anota en `PATRONES_NUEVOS.md`
(insumo del futuro `aprender`).

### 5.2 APEX: emisor `generacion/emisores/apex.py`

Lo invoca `generar --destino apex`; el argumento `choices` de `cli.py` pasa a aceptar `react` y `apex`. El emisor
reutiliza de `emisores/react.py` lo que no depende del destino: lectura del plan, `_tareas` y el armado de la
trazabilidad, con las filas a mano que reemplazan a las pendientes. Esas funciones se mueven a un módulo común
(`generacion/comun.py`) sin cambiar la salida de React; la golden de React lo comprueba.

**Requisito:** que exista `clientes/<c>/apex/aplicacion/`, creada desde `apex/plantillas/aplicacion/`, igual que
React exige su app. Si falta, `ErrorGenerar` con el paso que hay que hacer.

**Qué se reescribe en cada ejecución (dueño: `generar`):**
- `aplicacion/pages/p<NNNNN>-<alias>.apx` de cada página generada. Los números se reservan así: en el bloque de 100
  del módulo, las páginas generadas ocupan desde `<base>+00` hacia arriba y las manuales quedan en `<base>+50..99`.
- `aplicacion/shared-components/lists/navigation-menu.apx`: Inicio más una entrada por formulario generado (título:
  el del plan, con el mismo `SUPUESTO:` que en React). *Decisión mía:* el generador es dueño del archivo; una entrada
  manual se agrega desde `clientes/<c>/config/generacion.yaml` (`menu_extra`), no a mano en el `.apx`.
- LOV compartidas sin binds del plan: `shared-components/lovs/<tabla>-<columna>.apx`.
- `<MÓDULO>/generado/`: `TRAZABILIDAD_<FORM>.md`, `TAREAS_IA.json` (`destino`: el paquete manual) y
  `manifiesto_generado.json`, con la lista de archivos que escribió. `generar` borra antes los archivos del
  manifiesto anterior, para que no queden páginas huérfanas si cambia el plan.

**Qué se crea solo si falta (dueño: la persona o la IA):**
- `<MÓDULO>/sql/<mod>_<form>_manual_pkg.sql`: especificación y cuerpo con los ganchos de §5.3 vacíos.
- Las páginas manuales en `<base>+50..99`: no las crea `generar`; la skill las agrega cuando una tarea necesita
  interfaz que no cabe en un gancho.

**Por pantalla del plan** (`pantallas[]`), siguiendo el patrón de las páginas 1000/1001 de formstoreact:
- Página de listado: Interactive Report sobre `tabla` con el `where` y el `order_by` del plan (orden por la clave si
  no tiene ORDER BY, como dice la convención), paginación `rowRangesXToYOfZ`, enlace por fila a la modal y botón de
  alta si `operaciones.insertar`. Refresco con `apexafterclosedialog`.
- Página modal: región `form` con `allowedOperations` según `operaciones`, un ítem por campo (tipo, longitud,
  obligatorio, visible y solo lectura del plan; la longitud efectiva sale de la BD como en React), con LOV si el
  campo tiene una sin binds, y los procesos `formInitialization`, `formAutoRowProcessing` y `closeDialog`.
- Clave del registro: ROWID, como en React (no se inventan claves primarias).
  *SUPUESTO a verificar en el piloto:* que la región `form` de APEX 26.2 acepte ROWID como clave en APEXlang. Si no,
  se usa la clave primaria de la instantánea de BD y, si no la hay, la pantalla baja a pendiente_ia.
- Detalle (`filtros` con `fuente: bloque`): región IR en la modal del maestro, filtrada por los ítems del maestro,
  con su propia modal. *Decisión mía,* porque un IR no propaga una «fila elegida» como la pantalla de React.

**Lo que el emisor APEX aún no cubre** (lookups POST-QUERY, LOV con binds, criterios y parámetros de pantalla) no se
genera a medias: su id pasa a `pendiente_ia` en la trazabilidad APEX con la razón `sin generador en destino apex`,
y entra en `TAREAS_IA.json`. Las cifras generado/IA/humano por destino van en `manifiesto_generado.json`.

### 5.3 Contrato del paquete manual

Ganchos genéricos por bloque, con firma fija, para que una página generada nunca llame a algo que no existe
(paralelo a `Reglas` y `ReglasWeb` de React):

```
procedure al_cargar      (p_bloque varchar2);                       -- formInitialization (POST-QUERY, WHEN-NEW-*)
function  validar        (p_bloque varchar2) return varchar2;      -- validación de página; texto de error o null
procedure antes_de_guardar(p_bloque varchar2, p_operacion varchar2); -- PRE-INSERT/UPDATE/DELETE; raise → error
procedure despues_de_guardar(p_bloque varchar2, p_operacion varchar2);
```

- Las páginas generadas llaman siempre a estos cuatro, con procesos y validaciones antes y después del
  `formAutoRowProcessing` y un `comments` que indica que son ganchos.
- El código manual lee y escribe ítems con `v('P<pág>_<ITEM>')` y `apex_util.set_session_state`.
  *Decisión mía:* no se usan binds de página, porque no compilan dentro de un paquete.
- Los errores de negocio se lanzan con `raise_application_error(-20xxx, ...)`, como en React.
- Las acciones de botón que el Forms tenía se resuelven en la página manual o con una tarea `pendiente_ia` cuyo
  destino es la página manual. El generador no crea botones que no sabe implementar.

### 5.4 Skill `migrar-apex` sobre lo generado

Mismo ciclo que React (§5.1), con estos cambios: los destinos son `<mod>_<form>_manual_pkg.sql` (compilado con SQLcl
contra `lx-oracle`) y las páginas manuales `<base>+50..99`; luego `apex validate` + `apex import` de `aplicacion/`.
`scripts/apex.sh subir <c>` ya compila `*/sql/*.sql` e importa: sirve como paso de cierre. La regla de «máximo 3
ciclos por página» se mantiene para las páginas manuales.

## 6. Pruebas

- `tests/test_generar_apex.py` con el fixture `tests/fixtures/generacion/` (el mismo de React): archivos esperados,
  determinismo (dos ejecuciones con los mismos bytes), números de página y `executionMappingIdentifier` únicos, que
  no se pise el paquete manual, que se borren los huérfanos del manifiesto anterior, que `cobertura` dé 0/0 sobre la
  trazabilidad generada y que lo no cubierto aparezca como pendiente_ia.
- Golden de las páginas APEX (`LX_ACTUALIZAR_GOLDEN=1`, como en `test_forms_xml.py`).
- `apex validate` del fixture cuando SQLcl esté disponible (`LX_SQLCL`); si no, `pytest.skip` con mensaje.
- La golden de React no cambia tras mover funciones a `comun.py`.
- Piloto manual: formstoreact (ejecutar `clasificar`, `planificar` y `generar --destino apex` sobre su salida),
  `scripts/apex.sh subir formstoreact` y prueba en el navegador frente a las páginas hechas a mano.
  *Decisión mía:* las páginas generadas del piloto ocupan los números de las hechas a mano (1000/1001, 1100/1101).
  Como `clientes/` no se versiona, antes se copia `clientes/formstoreact/apex/` a
  `clientes/formstoreact/apex_a_mano/` para comparar y poder volver atrás.

## 7. Lo que queda a criterio de quien construye

- La forma exacta de las plantillas jinja2 de cada `.apx`, copiadas de las exportaciones reales.
- El algoritmo de `executionMappingIdentifier` (determinista y único: `<página><nn>`).
- Los nombres de los ganchos dentro de las páginas (procesos y validaciones) y el orden de las secuencias.
- Cómo se reparte el código común entre `comun.py` y los emisores.

## 8. Pasos

1. React: la skill y la guía (§5.1). Se cierra con FIANZAS de La Regional ejecutado con la skill nueva (debe dar 0
   tareas y `cobertura` 0/0, sin cambios de código).
2. Mover lo común a `comun.py` (sin cambio en la golden de React).
3. Emisor APEX (§5.2–5.3) más sus pruebas.
4. SQLcl (con aprobación) y piloto formstoreact.
5. Skill `migrar-apex` (§5.4), `docs/flujo-migracion.md`, `context.md` §6, §8 y §9, y `CLAUDE.md`.
