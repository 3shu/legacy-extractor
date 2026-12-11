# Paso 12e — Extracción a paquetes de BD: plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `planificar` extrae de forma determinista a `LX_<FORM>` los triggers y unidades que solo trabajan con datos; `generar` copia el paquete y pasa la firma a `TAREAS_IA.json`; `sombra/lx_paquetes.py` lo compila en `lx-oracle` y prueba la equivalencia.

**Architecture:** módulo puro `generacion/paquetes.py` (selección, firma, traducción del error, texto `.pks/.pkb`), llamado desde `plan.py` al final de `planificar_formulario`. Los emisores solo copian archivos y una clave más. La parte con red y DDL vive en `sombra/` junto a `lx_sombra.py`.

**Tech Stack:** Python 3.13, pydantic, PyYAML, pytest, python-oracledb (solo en `sombra/`). Sin dependencias nuevas.

**Spec:** `docs/superpowers/specs/2026-12-11-extraccion-paquetes-design.md`

## Global Constraints

- Identificadores generados ≤ 30 caracteres; si se pasan: primeros 25 + `_` + 4 hex de `sha1(nombre completo)`.
- Paquete `LX_<FORM>`; procedimiento de trigger `<BLOQUE>_<ITEM>_<EVENTO>` (guiones → `_`, sin partes vacías); la unidad conserva su nombre.
- Error: `MESSAGE(x)` → `v_lx_mensaje := x`; `RAISE FORM_TRIGGER_FAILURE` → `RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje)`; `v_lx_mensaje VARCHAR2(4000)`.
- Desactivado por defecto: `generacion.yaml` → `extraer_paquetes: true`.
- `planificar` sin red, determinista, sin fechas. Todo procedimiento lleva `-- Origen: <id de cobertura>`.
- Mensajes, comentarios y documentación en español. Nada de nombres de clientes en `src/` ni en fixtures.
- No afirmar que algo funciona sin ejecutarlo; al terminar, actualizar `context.md` §8/§9 y `CLAUDE.md`.

## Review Focus

- Código con `DECLARE` propio: sus declaraciones pasan a la sección `IS` del procedimiento y el cuerpo compila (Task 2, `test_declare_pasa_a_is`).
- El mismo ítem leído y escrito en distintos puntos (p. ej. `:B.TOTAL := :B.TOTAL + 1`) → `IN OUT`, no dos parámetros (Task 2, `test_modos`).
- MESSAGE dentro de un IF cuyo RAISE está fuera del IF → descartado (`mensaje_sin_raise`), no traducido (Task 1, `test_mensaje_en_otro_nivel`).
- Mayúsculas/minúsculas mezcladas en `:Bloque.Item` y en `Form_Trigger_Failure` (Task 1 y 2: las pruebas usan casos mixtos).
- Volver a ejecutar `planificar` cuando `LX_<FORM>` ya está instalado y reextraído con `db-extraer` no debe bloquearse (Task 3, `test_paquete_existente_igual_no_bloquea`).

---

### Task 1: Núcleo textual (`traducir_errores`, `nombre_corto`, `tipo_plsql`)

**Files:**
- Create: `src/legacy_extractor/generacion/paquetes.py`
- Test: `tests/test_paquetes.py`

**Interfaces:**
- Produces:
  - `nombre_corto(nombre: str) -> str` (mayúsculas, ≤ 30)
  - `tipo_plsql(tipo_dato: str | None) -> str` → `"NUMBER"` (NUMBER, INT, INTEGER, MONEY, *NUMBER*), `"DATE"` (DATE, DATETIME), si no `"VARCHAR2"`
  - `traducir_errores(codigo: str) -> tuple[str, bool] | None`: devuelve `(código traducido, usa_mensaje)`; `None` si hay un MESSAGE sin `RAISE FORM_TRIGGER_FAILURE` posterior en la misma secuencia.

- [ ] **Step 1: Pruebas que fallan**

```python
def test_nombre_corto():
    assert nombre_corto("lx_orders") == "LX_ORDERS"
    largo = "ORDER_ITEMS_PRODUCT_ID_FK_WHEN_VALIDATE_ITEM"
    c = nombre_corto(largo)
    assert len(c) == 30 and c.startswith(largo[:25] + "_") and c == nombre_corto(largo)

def test_tipo_plsql():
    assert [tipo_plsql(t) for t in ("Number", "DATE", "DateTime", "Char", None)] == ["NUMBER", "DATE", "DATE", "VARCHAR2", "VARCHAR2"]

def test_mensaje_y_raise_con_sentencia_en_medio():
    cod = "IF x THEN\n  Message('No se puede');\n  CLOSE c;\n  RAISE Form_Trigger_Failure;\nEND IF;"
    out, usa = traducir_errores(cod)
    assert usa and "v_lx_mensaje := 'No se puede';" in out and "CLOSE c;" in out
    assert "RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje);" in out and "MESSAGE" not in out.upper().replace("V_LX_MENSAJE", "")

def test_when_others():
    out, _ = traducir_errores("BEGIN x; EXCEPTION WHEN OTHERS THEN MESSAGE(SUBSTR(SQLERRM,1,200)); RAISE FORM_TRIGGER_FAILURE; END;")
    assert "v_lx_mensaje := SUBSTR(SQLERRM,1,200);" in out

def test_raise_sin_mensaje():
    out, usa = traducir_errores("RAISE FORM_TRIGGER_FAILURE;")
    assert usa and out.strip() == "RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje);"

def test_mensaje_suelto_descarta():
    assert traducir_errores("MESSAGE('hola');\nx := 1;") is None

def test_mensaje_en_otro_nivel():
    assert traducir_errores("IF a THEN MESSAGE('m'); END IF;\nRAISE FORM_TRIGGER_FAILURE;") is None

def test_respeta_cadenas_y_comentarios():
    cod = "-- MESSAGE('no')\nv := 'RAISE FORM_TRIGGER_FAILURE';"
    assert traducir_errores(cod) == (cod, False)
```

- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_paquetes.py` → FAIL (ImportError).

- [ ] **Step 3: Implementar en `paquetes.py`**

Trabajar sobre `plsql.lexer.tokenizar` (reconstruir el texto concatenando `Token.texto`; cadenas y comentarios intactos). Comprobación de nivel para cada `MESSAGE` (ident, mayúsculas) seguido de `(`: recorrer los tokens significativos desde el `;` que cierra su sentencia con `nivel = 0`; `BEGIN`, `IF` (no precedido de `END`), `LOOP` (no precedido de `END`), `CASE` (no precedido de `END`) suben el nivel; `END` lo baja; con `nivel == 0`, `RAISE FORM_TRIGGER_FAILURE` → válido; con `nivel == 0`, `ELSE`, `ELSIF`, `WHEN`, `EXCEPTION` o un `END` que dejaría el nivel en −1, o el final del texto → `None`. Reemplazo: `MESSAGE ( <args> )` → `v_lx_mensaje := <args>` (args = texto entre los paréntesis exteriores; si hay dos argumentos, solo el primero); `RAISE FORM_TRIGGER_FAILURE` → `RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje)`.

- [ ] **Step 4:** `.venv/bin/pytest -q tests/test_paquetes.py` → PASS.

- [ ] **Step 5: Commit** — `git commit -m "12e: traducción del error de Forms y nombres cortos"`

---

### Task 2: Selección, firma y texto del paquete (`extraer`)

**Files:**
- Modify: `src/legacy_extractor/generacion/paquetes.py`
- Create: `tests/fixtures/paquetes/SINT_PKG_fmb.xml`, `tests/fixtures/paquetes/bd/LX_SINT_PKG.lxbd.json`, `tests/golden/paquetes/LX_SINT_PKG.pks`, `tests/golden/paquetes/LX_SINT_PKG.pkb`
- Test: `tests/test_paquetes.py`

**Interfaces:**
- Consumes: Task 1; `cobertura.elementos(f)`, `cobertura._triggers`, `generacion.comun.elemento_modelo(f, id_)`, `plsql.analyzer.buscar_builtin`.
- Produces:
  ```python
  @dataclass
  class Extraccion:
      paquete: str                      # LX_<FORM> ya acortado
      pks: str | None                   # None si no se extrae nada
      pkb: str | None
      elementos: dict[str, dict]        # id → {"paquete": {...}} o {"paquete_descartado": "<regla>"}
      avisos: list[str]

  def extraer(f: Formulario, plan: dict, bd: dict[str, str]) -> Extraccion
  ```
  `plan` es el dict de `planificar_formulario` (usa `elementos[id]["via"]` y `pantallas[*].campos` para tabla/columna). `bd`: nombre de objeto en mayúsculas (`PKG_PRICING`, `F_X`, `LX_SINT_PKG`) → texto del código (especificación de paquete o código de la rutina; `""` si no tiene).
  Valor de `"paquete"`: `{"nombre", "procedimiento", "parametros": [{"nombre", "item", "modo", "tipo", "tabla", "columna"}], "error": -20000, "secuencia": bool}`.
  Reglas de descarte (texto exacto): `sin_sql`, `categoria:<cat>`, `consulta:<SIMBOLO>`, `control_errores:<SIMBOLO>`, `mensaje:<SIMBOLO>`, `mensaje_sin_raise`, `llamada:<SIMBOLO>`, `unidad_con_items`, `builtin:<NOMBRE>`.

- [ ] **Step 1: Fixture sintético**

`SINT_PKG_fmb.xml` (mismo formato que `tests/fixtures/generacion/SINT_GEN_fmb.xml`), bloque `B01` sobre tabla `LX_PRODUCTOS` (ítems `CODIGO` NUMBER, `PRECIO` NUMBER, `TOTAL` NUMBER, `CANTIDAD` NUMBER, `NOMBRE` Char) y triggers, uno por caso:
`B01.PRE-INSERT` (`SELECT lx_seq.NEXTVAL INTO :B01.Codigo FROM DUAL;`), `B01.CODIGO.WHEN-VALIDATE-ITEM` (DECLARE con cursor sobre `lx_productos` + `Message(...); CLOSE c; RAISE Form_Trigger_Failure;` + `:B01.PRECIO := pkg_lx.precio(:B01.CODIGO);` + `:B01.TOTAL := :B01.TOTAL + 1;`), `B01.CANTIDAD.WHEN-VALIDATE-ITEM` (solo aritmética → `sin_sql`), `B01.NOMBRE.WHEN-VALIDATE-ITEM` (SELECT + `MESSAGE('aviso');` suelto → `mensaje_sin_raise`), `B01.POST-INSERT` (SELECT + `:GLOBAL.X` → `categoria:variable_global`), `B01.KEY-COMMIT` (`COMMIT_FORM;` → `categoria:transaccion`), `B01.WHEN-NEW-RECORD-INSTANCE` (SELECT + `lib_cliente.algo(:B01.CODIGO)` sin resolver → `llamada:LIB_CLIENTE.ALGO`), `B01.PRECIO.WHEN-VALIDATE-ITEM` (`SELECT … INTO :B01.PRECIO …` + `CALCULAR_DESCUENTO(:B01.PRECIO);`) y la unidad `CALCULAR_DESCUENTO(p IN OUT NUMBER)` (solo SQL, sin ítems → privada). Un trigger con un nombre que pase de 30 caracteres en `<BLOQUE>_<ITEM>_<EVENTO>`.
`LX_SINT_PKG.lxbd.json`: copiar el formato de `tests/fixtures/bd/LX_SINT.lxbd.json` con el paquete `PKG_LX` (función `precio`) y la secuencia `LX_SEQ`.

- [ ] **Step 2: Pruebas que fallan** (helper `_extraccion()` que corre `analizar` + `clasificar` + `planificar` del fixture sin la extracción activada, o arma el modelo y el plan con `planificar_formulario`, y llama a `extraer`)

```python
def test_seleccion():
    e = _extraccion().elementos
    assert e["TRIGGER:B01.CANTIDAD.WHEN-VALIDATE-ITEM"] == {"paquete_descartado": "sin_sql"}
    assert e["TRIGGER:B01.NOMBRE.WHEN-VALIDATE-ITEM"] == {"paquete_descartado": "mensaje_sin_raise"}
    assert e["TRIGGER:B01.POST-INSERT"] == {"paquete_descartado": "categoria:variable_global"}
    assert e["TRIGGER:B01.KEY-COMMIT"] == {"paquete_descartado": "categoria:transaccion"}
    assert e["TRIGGER:B01.WHEN-NEW-RECORD-INSTANCE"] == {"paquete_descartado": "llamada:LIB_CLIENTE.ALGO"}
    assert "paquete" in e["TRIGGER:B01.PRE-INSERT"] and e["TRIGGER:B01.PRE-INSERT"]["paquete"]["secuencia"]

def test_modos():
    p = {x["item"]: x for x in _extraccion().elementos["TRIGGER:B01.CODIGO.WHEN-VALIDATE-ITEM"]["paquete"]["parametros"]}
    assert (p["B01.CODIGO"]["modo"], p["B01.PRECIO"]["modo"], p["B01.TOTAL"]["modo"]) == ("IN OUT", "OUT", "IN OUT")
    assert {k: p["B01.CODIGO"][k] for k in ("nombre", "tipo", "tabla", "columna")} == \
        {"nombre": "p_codigo", "tipo": "NUMBER", "tabla": "LX_PRODUCTOS", "columna": "CODIGO"}

def test_unidad_privada_y_llamada_local():
    x = _extraccion()
    assert "paquete" in x.elementos["TRIGGER:B01.PRECIO.WHEN-VALIDATE-ITEM"]
    assert "CALCULAR_DESCUENTO" not in x.pks and "PROCEDURE CALCULAR_DESCUENTO" in x.pkb.upper()

def test_declare_pasa_a_is():
    pkb = _extraccion().pkb
    assert "DECLARE" not in pkb.upper() and "v_lx_mensaje VARCHAR2(4000);" in pkb

def test_origen_y_longitud():
    x = _extraccion()
    assert x.pkb.count("-- Origen: ") == sum("paquete" in v for v in x.elementos.values())
    assert all(len(v["paquete"]["procedimiento"]) <= 30 for v in x.elementos.values() if "paquete" in v)

def test_golden():  # LX_ACTUALIZAR_GOLDEN=1 los reescribe, como en test_forms_xml
    x = _extraccion()
    assert (x.pks, x.pkb) == (GOLDEN_PKS.read_text(), GOLDEN_PKB.read_text())
```

- [ ] **Step 3:** `.venv/bin/pytest -q tests/test_paquetes.py` → FAIL.

- [ ] **Step 4: Implementar `extraer`**

Reglas en el orden de §3.1 del diseño, sobre `elemento_modelo(f, id_).codigo.hallazgos`, solo para ids `TRIGGER:`/`UNIDAD:` cuya `via` sea `pendiente_ia`:
- Categorías permitidas: `consulta` con símbolo en {SELECT, INSERT, UPDATE, DELETE, MERGE, SECUENCIA} (otro → `consulta:<S>`), `referencia_item`, `llamada`, `control_errores` con símbolo RAISE o WHEN OTHERS (otro → `control_errores:<S>`), `mensaje` con símbolo MESSAGE (otro → `mensaje:<S>`). Cualquier otra → `categoria:<cat>`.
- `sin_sql` si no hay `consulta` permitida ni `llamada` resuelta a `bd`.
- `llamada`: resuelta si el símbolo (o su prefijo antes del punto) está en `bd`, o es una unidad del formulario que también se extrae (resolver unidades primero, hasta punto fijo). Si no → `llamada:<S>`.
- Unidad con `referencia_item` → `unidad_con_items`.
- `traducir_errores` → `None` → `mensaje_sin_raise`.
- Red de seguridad tras traducir: cualquier identificador que `buscar_builtin` reconozca (como `sombra/lx_sombra.bind_items`) → `builtin:<N>`.
Firma: un parámetro por `:BLOQUE.ITEM` (`p_<item>` en minúsculas; si dos bloques comparten ítem, `p_<bloque>_<item>`); modo por la unión de accesos (`lectura` → IN, `escritura` → OUT, ambos o `None` → IN OUT); tipo con `tipo_plsql(item.tipo_dato)`; `tabla`/`columna` del campo en `plan["pantallas"]` (o `None`). Orden de parámetros: el de primera aparición en el código.
Cuerpo: reemplazar binds por tokens (`:B01.Codigo` → `p_codigo`). Si empieza por `DECLARE`, quitar esa palabra y poner sus declaraciones tras `IS`; si no, envolver en `BEGIN … END;`. `v_lx_mensaje VARCHAR2(4000);` solo si `usa_mensaje`. Unidades: copiar su texto tal cual (ya es `PROCEDURE/FUNCTION … IS … END;`), solo en el cuerpo y antes de los procedimientos de triggers. Encabezado de cada procedimiento: `-- Origen: <id>`. `.pks`: `CREATE OR REPLACE PACKAGE <paquete> AS … END <paquete>;\n/`; `.pkb` análogo con `PACKAGE BODY`.
Colisión: si `paquete` está en `bd` y su texto no coincide con el `.pks` generado (comparar ambos en mayúsculas, sin espacios, sin `CREATE OR REPLACE` ni la `/` final) → `pks = pkb = None`, elementos sin `paquete` y aviso `"<paquete> ya existe en la BD con otro contenido: no se genera"`.

- [ ] **Step 5:** generar golden con `LX_ACTUALIZAR_GOLDEN=1 .venv/bin/pytest -q tests/test_paquetes.py`, leer el `.pkb`/`.pks` y comprobar a mano que el cuerpo es el original con solo los cambios de Global Constraints. Luego `.venv/bin/pytest -q tests/test_paquetes.py` → PASS.

- [ ] **Step 6:** Compilación en vivo: `test_compila_en_lx_oracle` crea en `LX_SINT` (con `LX_SOMBRA_*` de `.env`; `pytest.skip` con mensaje si no hay conexión) la tabla y la secuencia mínimas del fixture y `PKG_LX` si faltan, compila `.pks/.pkb` y afirma que `USER_ERRORS` está vacío para `LX_SINT_PKG`. Correrla con la BD levantada → PASS.

- [ ] **Step 7: Commit** — `git commit -m "12e: selección, firma y texto del paquete"`

---

### Task 3: `planificar` escribe los paquetes

**Files:**
- Modify: `src/legacy_extractor/generacion/plan.py` (`_config`, `planificar_formulario`, `planificar`)
- Test: `tests/test_planificar.py`

**Interfaces:**
- Consumes: `paquetes.extraer` (Task 2).
- Produces: `cfg["extraer_paquetes"]: bool`; `<salida>/plan/paquetes/LX_<FORM>.pks|.pkb`; en `plan["elementos"][id]`: `razon = "extraído a <PAQ>.<PROC>: conectar la llamada"` + clave `paquete`, o clave `paquete_descartado`; `plan["paquete"] = "<LX_FORM>" | None`. `planificar()` imprime los avisos de `Extraccion.avisos`.

- [ ] **Step 1: Pruebas que fallan**

```python
def test_paquetes_desactivados_por_defecto(tmp_path):
    salida = preparar(tmp_path, fixture=FIXTURE_PAQ)
    assert not (salida / "plan/paquetes").exists()
    assert "paquete" not in json.loads((salida / "plan/SINT_PKG.json").read_text())["elementos"]["TRIGGER:B01.PRE-INSERT"]

def test_paquetes_activados(tmp_path):
    cliente = tmp_path / "cfg"; cliente.mkdir()
    (cliente / "generacion.yaml").write_text("extraer_paquetes: true\n")
    salida = preparar(tmp_path, cliente, FIXTURE_PAQ)
    plan = json.loads((salida / "plan/SINT_PKG.json").read_text())
    e = plan["elementos"]["TRIGGER:B01.PRE-INSERT"]
    assert e["via"] == "pendiente_ia" and e["razon"].startswith("extraído a LX_SINT_PKG.")
    assert (salida / "plan/paquetes/LX_SINT_PKG.pkb").is_file() and plan["paquete"] == "LX_SINT_PKG"

def test_paquete_existente_igual_no_bloquea(tmp_path): ...
    # copiar el .pks generado como código de LX_SINT_PKG en la instantánea del fixture, reanalizar y planificar:
    # se genera igual y sin aviso; con un .pks distinto: sin paquete y aviso en la salida.
```

`FIXTURE_PAQ = RAIZ / "tests/fixtures/paquetes"`. El `generacion.yaml` con claves desconocidas sigue fallando (ampliar el conjunto aceptado a `{"bloques_estandar", "bloques_humano", "extraer_paquetes"}`).

- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_planificar.py` → FAIL.

- [ ] **Step 3:** Implementar: en `planificar()` armar `bd` desde `modelo/objeto_bd` (nombre → `codigo.texto` de `paquete`, `funcion`, `procedimiento`, `secuencia`); en `planificar_formulario`, si `cfg["extraer_paquetes"]`, llamar a `extraer` tras calcular `estado` y fusionar; devolver los textos a `planificar()` para escribirlos en `plan/paquetes/`.

- [ ] **Step 4:** `.venv/bin/pytest -q` → PASS (todas: los golden de `generar` no cambian porque la extracción está desactivada).

- [ ] **Step 5: Commit** — `git commit -m "12e: planificar extrae a paquetes con extraer_paquetes"`

---

### Task 4: `generar` copia los paquetes y pasa la firma

**Files:**
- Modify: `src/legacy_extractor/generacion/comun.py` (`tareas`; nueva `copiar_paquetes`), `emisores/react.py`, `emisores/apex.py`
- Modify: `.claude/skills/migrar-react/SKILL.md`, `.claude/skills/migrar-apex/SKILL.md`
- Test: `tests/test_generar.py`, `tests/test_generar_apex.py`

**Interfaces:**
- Consumes: archivos y claves de Task 3.
- Produces: `copiar_paquetes(salida: Path, planes: list[dict], carpeta_sql: Path) -> list[str]` (copia `plan/paquetes/<plan["paquete"]>.pks|.pkb` de cada plan con paquete; devuelve rutas relativas a `carpeta_sql.parent.parent`). Destinos: React `<destino-dir>/<MÓDULO>/sql/`, APEX `<destino-dir>/<MÓDULO>/sql/` (junto al `_manual_pkg.sql`, que no se toca). En `tareas()`: si el elemento trae `paquete`, la tarea lo incluye tal cual (`tarea["paquete"] = e["paquete"]`).

- [ ] **Step 1: Pruebas que fallan** (una por destino, con el fixture de paquetes y `extraer_paquetes: true`):

```python
def test_generar_copia_paquete(tmp_path):
    ...  # planificar + generar SINT_PKG --destino react
    assert (destino / "MOD_SINT_PKG/sql/LX_SINT_PKG.pkb").read_text() == (salida / "plan/paquetes/LX_SINT_PKG.pkb").read_text()
    t = {x["id"]: x for x in json.loads((destino / "MOD_SINT_PKG/generado/TAREAS_IA.json").read_text())["tareas"]}
    assert t["TRIGGER:B01.PRE-INSERT"]["paquete"]["nombre"] == "LX_SINT_PKG"
```

(Usar el nombre de módulo que dé la propuesta automática para el fixture; leerlo del plan en la prueba.)

- [ ] **Step 2:** FAIL → implementar → `.venv/bin/pytest -q` → PASS (los golden de `generar_react` no cambian).

- [ ] **Step 3: Skills** — en ambas `SKILL.md`, en la sección que resuelve `TAREAS_IA.json`, añadir: «Una tarea con `paquete` no se reimplementa: se llama a `<nombre>.<procedimiento>` con los ítems según `parametros` (modo IN/OUT/IN OUT); ORA-20000 se muestra como error con su texto. El paquete ya está en `<MÓDULO>/sql/`. Fila de trazabilidad: `<id>` → la llamada.» `.venv/bin/pytest -q tests/test_motor_apex.py tests/test_motor_react.py` → PASS.

- [ ] **Step 4: Commit** — `git commit -m "12e: generar copia los paquetes y pasa la firma a TAREAS_IA"`

---

### Task 5: `sombra/lx_paquetes.py` (compilar y probar equivalencia)

**Files:**
- Create: `sombra/lx_paquetes.py`
- Test: `tests/test_lx_paquetes.py`

**Interfaces:**
- Consumes: `plan/<FORM>.json` (claves `paquete` por elemento), `plan/paquetes/*.pks|.pkb`, `modelo/formulario/<FORM>.json` (código original), `lx_sombra.cargar_env`, `lx_sombra.bind_items` (solo su sustitución de binds: llamarla sobre el código ya traducido con `traducir_errores`).
- Produces: CLI `.venv/bin/python sombra/lx_paquetes.py <salida> <FORM>`; funciones puras `casos(parametros: list[dict], valores: dict[str, list], limite: int = 20) -> list[dict]` y `iguales(legado: dict, paquete: dict, secuencia: bool) -> bool`; `<salida>/plan/paquetes/RESULTADOS_PAQUETE_<FORM>.md`; código de salida = diferencias.

- [ ] **Step 1: Pruebas que fallan** (puras + una en vivo)

```python
def test_casos_deterministas_y_limitados():
    ps = [{"nombre": "p_a", "modo": "IN"}, {"nombre": "p_b", "modo": "IN OUT"}, {"nombre": "p_c", "modo": "OUT"}]
    c = casos(ps, {"p_a": [1, 2, 3, None], "p_b": list(range(10)) + [None]})
    assert len(c) == 20 and c == casos(ps, {"p_a": [1, 2, 3, None], "p_b": list(range(10)) + [None]})
    assert all(set(x) == {"p_a", "p_b"} for x in c)

def test_iguales_secuencia_solo_nulidad():
    assert iguales({"p_id": 5, "error": None}, {"p_id": 6, "error": None}, secuencia=True)
    assert not iguales({"p_id": 5, "error": None}, {"p_id": None, "error": None}, secuencia=True)
    assert not iguales({"p_x": 1, "error": None}, {"p_x": 1, "error": (20000, "m")}, secuencia=False)

def test_fixture_en_vivo_cero_diferencias(tmp_path):  # pytest.skip si lx-oracle no responde
    ...  # planificar el fixture de paquetes con extraer_paquetes y ejecutar main([salida, "SINT_PKG"]) → 0
```

- [ ] **Step 2:** FAIL → implementar:
  1. Conexión con `LX_SOMBRA_*` (`autocommit = False`). Ejecutar `.pks` y `.pkb` sin la `/` final; diferencia si `USER_ERRORS` tiene filas para el paquete (listarlas en el informe).
  2. Valores por parámetro IN/IN OUT: con `tabla`/`columna`, `SELECT DISTINCT <col> FROM <tabla> WHERE <col> IS NOT NULL ORDER BY 1 FETCH FIRST 3 ROWS ONLY` + `None`; si no, por tipo: NUMBER `[None, 0, 1]`, VARCHAR2 `[None, "A"]`, DATE `[None, date(2020, 1, 1)]`. `casos`: producto cartesiano en ese orden, primeros 20.
  3. Legado: `traducir_errores(original)` → envolver como en el paquete (`DECLARE v_lx_mensaje VARCHAR2(4000); <declaraciones> BEGIN … END;`) → `bind_items`. Paquete: `BEGIN <PAQ>.<PROC>(p_x => :p_x, …); END;` (la unidad no se llama directamente). Cada caso entre `SAVEPOINT lx` y `ROLLBACK TO lx`; salida = valores OUT/IN OUT + `error` (`(código, texto)` de `DatabaseError` o `None`).
  4. Informe Markdown: tabla caso / legado / paquete / ¿coincide?, errores de compilación, resumen «N diferencias».
- [ ] **Step 3:** `.venv/bin/pytest -q tests/test_lx_paquetes.py` con la BD levantada → PASS (y el caso en vivo no se omite).
- [ ] **Step 4: Commit** — `git commit -m "12e: lx_paquetes compila y prueba la equivalencia"`

---

### Task 6: Piloto formstoreact, medición en La Regional y cierre

**Files:**
- Create/Modify: `clientes/formstoreact/config/generacion.yaml` (fuera de git), resultados en `clientes/formstoreact/…`
- Modify: `context.md` (§6 decisión, §8 paso 12e, §9 estado), `CLAUDE.md` (pieza 12e), `docs/flujo-migracion.md` (un párrafo: activar `extraer_paquetes`, `lx_paquetes.py`, aprobación del DBA del cliente)

- [ ] **Step 1:** `extraer_paquetes: true` en la configuración de formstoreact; `planificar clientes/formstoreact/salida --cliente clientes/formstoreact/config`. Esperado: `LX_ORDERS` con `ORDERS.PRE-INSERT`, `ORDER_ITEMS.PRE-INSERT` y `ORDER_ITEMS.PRODUCT_ID_FK.WHEN-VALIDATE-ITEM`; `QUANTITY.WHEN-VALIDATE-ITEM` → `sin_sql`; `CTRL.TOTALS_BTN` → `categoria:transaccion`. Si difiere, entender por qué antes de seguir.
- [ ] **Step 2:** `.venv/bin/python sombra/lx_paquetes.py clientes/formstoreact/salida ORDERS` → código 0 y `RESULTADOS_PAQUETE_ORDERS.md` con 0 diferencias.
- [ ] **Step 3:** `generar clientes/formstoreact/salida MOD_ORDERS --destino apex --destino-dir clientes/formstoreact/apex`; resolver con la skill `migrar-apex` solo las tareas con `paquete` (llamada desde el proceso o la validación de la página, fila en `TRAZABILIDAD_ORDERS.md`); `scripts/apex.sh subir formstoreact` sin errores; `verificar … --destino apex`: las diferencias de MOD_ORDERS bajan en el número de tareas resueltas.
- [ ] **Step 4:** La Regional: `planificar` con `extraer_paquetes: true` en una copia temporal de su configuración (sin dejarlo activado) → contar extraídos y descartes por regla; anotar las cifras en `context.md` §8. Sin compilar.
- [ ] **Step 5:** `.venv/bin/pytest -q` → todo verde salvo `test_bd_viva_coincide_con_fixtures` (fallo previo conocido; ahora también por `LX_ORDERS`/`LX_SINT_PKG` en la BD: anotarlo). Actualizar `context.md`, `CLAUDE.md` y `docs/flujo-migracion.md`. Commit `"12e: piloto formstoreact y cierre"`. Detenerse y esperar aprobación.
