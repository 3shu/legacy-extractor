# Fases `verificar` y `aprender` — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** subcomandos `verificar` (comprobación estructural de un módulo generado + manual) y `patrones proponer` /
`patrones promover` (de lo resuelto a mano a patrones del catálogo), y su cierre con los pilotos reales.

**Architecture:** `verificar.py` lee el manifiesto, `TAREAS_IA.json`, las trazabilidades y el modelo, y escribe
`VERIFICACION.md/.json`. `patrones/aprender.py` cruza las filas a mano con `clasificacion/` + `modelo/`, convierte la
forma normalizada (`firma.forma`) en firma y caso sintético, y mueve candidatos aprobados al catálogo. Nada nuevo
fuera de la biblioteca estándar, pydantic y PyYAML.

**Tech Stack:** Python 3.13, argparse, PyYAML, pytest. Comandos con `.venv/bin/`.

**Spec:** `docs/superpowers/specs/2026-12-10-verificar-aprender-design.md` (leer entero antes de empezar).

## Global Constraints

- Determinista, sin IA, sin red, sin dependencias nuevas; salida sin marcas de tiempo; JSON con `sort_keys` o en
  orden estable.
- Mensajes, comentarios y documentación en español; identificadores pueden ir en inglés.
- Nada del cliente (código, tablas, mensajes, triggers con nombre propio) en `patrones/`; solo cifras en `evidencia`.
- Un archivo esperado que falta es una diferencia, nunca un «0 diferencias».
- `pendiente-humano` cuenta como diferencia (decisión de Mario, 2026-12-10).
- Códigos de salida de `verificar`: 0 sin diferencias, 1 con diferencias, 2 sin manifiesto o sin modelo.
- Ids comparados en mayúsculas (como `cobertura`).
- Las carpetas `clientes/` no se versionan: los cambios en pilotos no van en commits.
- Detenerse al final del plan (y en el punto de control de la tarea 5) y esperar aprobación.

## Review Focus

1. Trazabilidad a mano con ids en minúsculas o con espacios dentro de las comillas → se comparan normalizados
   (mayúsculas, `strip`); prueba en tarea 2.
2. Falta el manifiesto o el modelo de un formulario → código 2 con mensaje, sin escribir `VERIFICACION.*`; prueba en
   tarea 2.
3. Un archivo del manifiesto borrado → diferencia con su ruta; prueba en tarea 2.
4. Trigger con nombre propio del cliente (sin prefijo estándar) en un candidato → no aparece en el YAML; prueba en
   tarea 3.
5. `promover` con `PENDIENTE` o con caso que no coincide → no mueve nada y el catálogo queda igual; prueba en tarea 4.

---

### Task 1: De forma normalizada a firma y caso sintético

**Files:**
- Create: `src/legacy_extractor/patrones/aprender.py`
- Modify: `src/legacy_extractor/patrones/catalogo.py` (`_CLAVES` += `"evidencia"`; docstring: `evidencia` = solo cifras, la llena `proponer`)
- Test: `tests/test_aprender.py`

**Interfaces:**
- Produces: `firma_desde_forma(forma: str) -> str`, `entrada_sintetica(forma: str) -> str`.

- [ ] **Step 1: Pruebas que fallan**

```python
from legacy_extractor.patrones.aprender import entrada_sintetica, firma_desde_forma
from legacy_extractor.patrones.firma import coincidir, compilar, forma

CODIGO = "BEGIN IF :B01.X IS NULL THEN MESSAGE('Falta'); RAISE FORM_TRIGGER_FAILURE; END IF; v := 3; END;"

def test_firma_desde_forma():
    f = firma_desde_forma(forma(CODIGO))
    assert f == "BEGIN IF {b1:bind} IS NULL THEN MESSAGE ( {s1:cadena} ) ; RAISE FORM_TRIGGER_FAILURE ; END IF ; {i1} := {n1:numero} ; END ;"
    assert coincidir(compilar(f), CODIGO)[0] is not None

def test_entrada_sintetica_coincide_y_es_anonima():
    e = entrada_sintetica(forma(CODIGO))
    assert "Falta" not in e and "B01" not in e and ":b1.c1" in e and "'texto1'" in e
    assert coincidir(compilar(firma_desde_forma(forma(CODIGO))), e)[0] is not None
    assert forma(e) == forma(CODIGO)
```

- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_aprender.py` → FAIL (`ImportError`).
- [ ] **Step 3: Implementar** en `aprender.py`. Recorrer los tokens de `forma.split(" ")`: `ID`→`{iN}`, `:B`→`{bN:bind}`,
  `'S'`→`{sN:cadena}`, `N`→`{nN:numero}` (contador propio por tipo, desde 1, en orden de aparición); el resto, igual.
  `entrada_sintetica`: mismos recorridos con `vN`, `:bN.cN`, `'textoN'`, `N`; una línea por `;` (como los casos de
  `patrones/pruebas/`). Añadir `evidencia` a `_CLAVES` en `catalogo.py`.
- [ ] **Step 4:** `.venv/bin/pytest -q tests/test_aprender.py tests/test_patrones.py` → PASS.
- [ ] **Step 5: Commit** `git commit -m "aprender: firma y caso sintético desde la forma normalizada"`.

---

### Task 2: `verificar`

**Files:**
- Create: `src/legacy_extractor/verificar.py`
- Modify: `src/legacy_extractor/cli.py` (subcomando `verificar`, `cmd_verificar`)
- Test: `tests/test_verificar.py`

**Interfaces:**
- Consumes: `cobertura.elementos`, `cobertura.ids_trazabilidad`, `cobertura.comparar`; `ADAPTADOR_DOCUMENTO` (como `cmd_cobertura`).
- Produces: `verificar(salida: Path, modulo: str, destino: str, destino_dir: Path, build: bool = False) -> dict`
  (el contenido de `VERIFICACION.json`); `ErrorVerificar(Exception)` para el código 2;
  `filas(md: str) -> dict[str, tuple[str, str]]` (id en mayúsculas → (celda Destino, celda Estado), Destino = 3.ª
  celda, Estado = última).

Reglas (spec §5): estado de fila por prefijo de la última celda (`generado`, `migrado`, `no migrado`,
`pendiente-ia`, `pendiente-humano`). Carpetas manuales React: `aplicacion/api/src/<mod>/manual/<dir>/` y
`aplicacion/web/src/features/<mod>/manual/<dir>/` (`mod`, `dir` del manifiesto); APEX: `paquete_manual` del
manifiesto. Ids de `Origen:`: `re.findall(r"[A-Z_]+:[^\s,()]+", linea_tras_Origen)` en mayúsculas. Ruta citada:
cada `` `…` `` con `/` y sin `...`, existe bajo `aplicacion/` o bajo `destino_dir`. Sombra: primer
`RESULTADOS_SOMBRA_<FORM>.md` bajo `destino_dir/<MÓDULO>` (`rglob`, orden estable), regex
`diferencias: (\d+)`. Herramientas: APEX → `apex validate -input aplicacion` con `LX_SQLCL` (por defecto la ruta de
`tests/test_generar_apex.py`), éxito si la salida contiene `Validation successful`; React con `build` →
`npm run build` en `aplicacion/api` y `aplicacion/web`. Trazabilidad a mano: `<MÓD>/TRAZABILIDAD_<FORM>.md`, o
`<MÓD>/TRAZABILIDAD.md` si no existe la primera.

- [ ] **Step 1: Pruebas que fallan** (reutilizar `preparar` de `test_planificar` y `_app`/`_generar` de `test_generar`):

```python
def _resuelto(tmp_path):
    """SINT_GEN con sus dos pendientes resueltos a mano y su Origen en manual/."""
    salida, destino = preparar(tmp_path), _app(tmp_path)
    (destino / "MOD_SINT_GEN").mkdir(parents=True)
    (destino / "MOD_SINT_GEN/TRAZABILIDAD_SINT_GEN.md").write_text(
        "| `TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED` | trigger | `web/.../manual` botones | no aplica | migrado |\n"
        "| `trigger:b02.when-validate-record ` | trigger | `api/.../manual` validar | no aplica | migrado |\n", encoding="utf-8")
    _generar(salida, destino)
    (destino / "aplicacion/api/src/mod-sint-gen/manual/sint-gen/reglas.ts").write_text(
        "// Origen: TRIGGER:B02.ANULAR.WHEN-BUTTON-PRESSED, TRIGGER:B02.WHEN-VALIDATE-RECORD\n", encoding="utf-8")
    return salida, destino

def _v(salida, destino, *extra):
    return main(["verificar", str(salida), "MOD_SINT_GEN", "--destino", "react", "--destino-dir", str(destino), *extra])

def test_verificar_sin_diferencias(tmp_path):
    salida, destino = _resuelto(tmp_path)
    assert _v(salida, destino) == 0
    j = json.loads((destino / "MOD_SINT_GEN/VERIFICACION.json").read_text(encoding="utf-8"))
    assert j["total_diferencias"] == 0 and j["formularios"]["SINT_GEN"]["sombra"] == "sin sombra"
    assert "omitido" in (destino / "MOD_SINT_GEN/VERIFICACION.md").read_text(encoding="utf-8")
    antes = (destino / "MOD_SINT_GEN/VERIFICACION.json").read_bytes()
    _v(salida, destino); assert (destino / "MOD_SINT_GEN/VERIFICACION.json").read_bytes() == antes

def test_cada_regla_da_diferencia(tmp_path):
    # Un caso por regla, cada uno parte de _resuelto en su propia subcarpeta de tmp_path:
    #  - sin resolver nada (solo generar) → diferencias "pendiente-ia" de los 2 ids y tareas en TAREAS_IA.json
    #  - fila a mano "pendiente-humano: prueba" → diferencia que contiene "pendiente-humano"
    #  - reglas.ts sin la línea Origen → diferencia que contiene "Origen" y TRIGGER:B02.WHEN-VALIDATE-RECORD
    #  - borrar un archivo de "archivos" del manifiesto → diferencia con esa ruta
    #  - fila "no migrado" con Destino vacío → diferencia "sin razón"
    #  - RESULTADOS_SOMBRA_SINT_GEN.md con "Comparaciones: 3 · diferencias: 1 · no cubre: 0" → diferencia de sombra
    # En todos: código 1 y el texto aparece en VERIFICACION.md.
    ...

def test_errores(tmp_path):
    salida, destino = _resuelto(tmp_path)
    assert main(["verificar", str(salida), "NO_EXISTE", "--destino", "react", "--destino-dir", str(destino)]) == 2
    (salida / "modelo/formulario/SINT_GEN.json").unlink()
    assert _v(salida, destino) == 2
```

  Escribir `test_cada_regla_da_diferencia` como seis pruebas pequeñas o una parametrizada (una función que aplica
  la rotura por caso).
- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_verificar.py` → FAIL.
- [ ] **Step 3: Implementar** `verificar.py` y `cmd_verificar` (argumentos: `salida`, `modulo`, `--destino
  {react,apex}` obligatorio, `--destino-dir` obligatorio, `--build`). Consola: una línea por formulario
  (`<FORM>: N diferencias`) y la ruta de `VERIFICACION.md`. `VERIFICACION.md`: por formulario, tabla
  `| Comprobación | Resultado |` y lista de diferencias; al final las comprobaciones del módulo.
- [ ] **Step 4:** `.venv/bin/pytest -q tests/test_verificar.py` → PASS; `.venv/bin/pytest -q` → todo en verde.
- [ ] **Step 5: Commit** `git commit -m "verificar: comprobación estructural de un módulo generado y completado"`.

---

### Task 3: `patrones proponer`

**Files:**
- Modify: `src/legacy_extractor/patrones/aprender.py`, `src/legacy_extractor/cli.py` (subcomando `patrones` con
  subparsers `proponer` y `promover`; `promover` llega en la tarea 4)
- Create: `patrones/candidatos/LEEME.md` (escrito por `proponer`; el texto vive en `aprender.py`)
- Test: `tests/test_aprender.py`

**Interfaces:**
- Consumes: `firma_desde_forma`, `entrada_sintetica` (tarea 1); `verificar.filas` (tarea 2);
  `clasificar._cargar_modelo`, `clasificar._elementos`, `clasificar.clasificar_elemento`, `firma.forma`.
- Produces: `proponer(salida: Path, destino_dir: Path, catalogo: Path) -> list[dict]` (un dict por candidato:
  `cid, forma, formularios, elementos, lineas, resueltos_a_mano`, en el orden escrito). Escribe
  `catalogo/candidatos/<cid>/{<cid>.yaml, pruebas/entrada.pls, pruebas/esperado.json}`.

Algoritmo (spec §6): filas `migrado` de `destino_dir/*/TRAZABILIDAD_*.md` (no `generado/`) → ids con
`estado == "no_reconocido"` en `salida/clasificacion/<FORM>.json` → forma de su código (modelo) → para cada forma,
recorrer todos los `no_reconocido` del cliente: formularios (set), elementos, líneas, `Counter` de nombres de
trigger y niveles (o tipos de unidad) → ordenar por `(-formularios*lineas, forma)`. `cid = "c_" +
sha256(forma)[:8]`. Triggers en `aplica_a`: solo los que empiezan por `WHEN-`, `KEY-`, `PRE-`, `POST-`, `ON-`; si
alguno se omite, `descripcion: "PENDIENTE (se omitieron triggers con nombre propio)"`. Unidades: `aplica_a:
{unidades: [...]}` y `esperado.json` con `elemento: "unidad:<tipo>"`. Antes de escribir: `compilar` + `coincidir`
sobre `entrada.pls`; si falla, se omite y se informa. Borra y reescribe `catalogo/candidatos/`.

- [ ] **Step 1: Pruebas que fallan** sobre el fixture (catálogo en copia temporal: `shutil.copytree(RAIZ/"patrones", tmp/"patrones")`):

```python
def test_proponer(tmp_path):
    salida, destino, catalogo = _caso(tmp_path)   # _resuelto de test_verificar + copia del catálogo
    r = proponer(salida, destino, catalogo)
    assert r and all(c["resueltos_a_mano"] >= 1 and c["cid"].startswith("c_") for c in r)
    c = catalogo / "candidatos" / r[0]["cid"]
    y = yaml.safe_load((c / f"{r[0]['cid']}.yaml").read_text(encoding="utf-8"))
    assert y["estado"] == "candidato" and y["destinos"] == {"react": "PENDIENTE", "apex": "PENDIENTE"}
    assert set(y["evidencia"]) == {"formularios", "elementos", "lineas", "resueltos_a_mano"}
    texto = "".join(p.read_text(encoding="utf-8") for p in c.rglob("*") if p.is_file())
    assert "B02" not in texto and "ANULAR" not in texto       # nada del formulario
    assert proponer(salida, destino, catalogo) == r            # determinista
    assert [p.name for p in (catalogo / "candidatos").iterdir()] == sorted(["LEEME.md", *(x["cid"] for x in r)])

def test_trigger_con_nombre_propio_no_sale(tmp_path): ...   # renombrar en el modelo el trigger resuelto a "MI_TRIGGER": no está en aplica_a y descripcion avisa
def test_proponer_sin_trazabilidad(tmp_path): ...           # destino sin TRAZABILIDAD a mano → [] y LEEME.md solo
```

  Si en el fixture ninguno de los dos ids resueltos está en `no_reconocido`, añadir a `SINT_GEN_fmb.xml` un trigger
  sin patrón y su fila a mano (y regenerar golden si cambia algo: `LX_ACTUALIZAR_GOLDEN=1`).
- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_aprender.py` → FAIL.
- [ ] **Step 3: Implementar** `proponer` y `patrones proponer <salida> --destino-dir … [--catalogo] [--cliente]`
  (`--cliente` se pasa a `catalogo.cargar` solo para avisar si una forma ya la reconoce un patrón del cliente).
  Consola: tabla `cid | forma (60 car.) | formularios | elementos | líneas | a mano`.
- [ ] **Step 4:** `.venv/bin/pytest -q` → todo en verde.
- [ ] **Step 5: Commit** `git commit -m "patrones proponer: candidatos desde lo resuelto a mano"`.

---

### Task 4: `patrones promover`

**Files:**
- Modify: `src/legacy_extractor/patrones/aprender.py`, `src/legacy_extractor/cli.py`
- Test: `tests/test_aprender.py`

**Interfaces:**
- Consumes: `proponer` (tarea 3); `catalogo.cargar_patron`, `catalogo.cargar`; la lógica de caso de
  `tests/test_patrones.py` (`formulario`, `elemento`, `clasificar_elemento`) — moverla a `aprender.py` como
  `probar_caso(carpeta: Path, patrones: list[Patron]) -> str | None` (None = pasa; si no, el motivo) y que
  `test_patrones.py` la use.
- Produces: `promover(cid: str, capa: str, catalogo: Path, grupo: str | None = None) -> Path` (ruta del YAML
  promovido); `ErrorPromover(Exception)` con el motivo.

Reglas (spec §7): validar todo antes de tocar archivos; `estado: verificado`; quitar `evidencia`; `version` = 1 o
anterior + 1 si el `id` existe en la capa (entonces `grupo` por defecto = carpeta del anterior, que se reemplaza junto
con `pruebas/<id>/`); si no, `grupo` por defecto `aprendidos`; `esperado.json` → `<id>@<version>`; YAML escrito con
`yaml.safe_dump(sort_keys=False, allow_unicode=True)`; borrar `candidatos/<cid>/`.

- [ ] **Step 1: Pruebas que fallan**

```python
def test_promover(tmp_path):
    salida, destino, catalogo = _caso(tmp_path)
    cid = proponer(salida, destino, catalogo)[0]["cid"]
    with pytest.raises(ErrorPromover, match="PENDIENTE"):
        promover(cid, "base", catalogo)
    antes = sorted(p.relative_to(catalogo) for p in catalogo.rglob("*") if "candidatos" not in p.parts)
    _completar(catalogo, cid, id_="valida_obligatorio")      # edita id, descripcion y destinos
    ruta = promover(cid, "base", catalogo)
    assert ruta == catalogo / "base/aprendidos/valida_obligatorio.yaml"
    assert not (catalogo / "candidatos" / cid).exists()
    assert json.loads((catalogo / "pruebas/valida_obligatorio/esperado.json").read_text())["patron"] == "valida_obligatorio@1"
    assert any(p.id == "valida_obligatorio" for p in cargar(catalogo))
    assert main(["clasificar", str(salida), "--catalogo", str(catalogo)]) == 0
    assert "valida_obligatorio@1" in (salida / "clasificacion/SINT_GEN.json").read_text(encoding="utf-8")

def test_promover_reemplaza_sube_version(tmp_path): ...   # promover dos veces el mismo id → version 2, un solo YAML y una sola carpeta de pruebas
def test_promover_caso_roto_no_toca_nada(tmp_path): ...   # entrada.pls alterada → ErrorPromover; árbol del catálogo idéntico (comparar `antes`)
```

- [ ] **Step 2:** `.venv/bin/pytest -q tests/test_aprender.py` → FAIL.
- [ ] **Step 3: Implementar** `probar_caso` (y que `tests/test_patrones.py` lo use), `promover` y
  `patrones promover <cid> --capa {base,acselx} [--grupo] [--catalogo]`. Consola al terminar: ruta y
  «Siguiente: .venv/bin/pytest -q tests/test_patrones.py y legacy-extractor clasificar <salida>».
- [ ] **Step 4:** `.venv/bin/pytest -q` → todo en verde.
- [ ] **Step 5: Commit** `git commit -m "patrones promover: candidato aprobado al catálogo con sus pruebas"`.

---

### Task 5: Pilotos reales, patrón promovido y documentación

**Files:**
- Modify (fuera de git): `clientes/La_Regional/react/aplicacion/**/manual/**` (añadir `Origen:` que falten).
- Create (git): `patrones/<capa>/aprendidos/<id>.yaml`, `patrones/pruebas/<id>/`.
- Modify (git): `docs/flujo-migracion.md`, `context.md` §6, §8, §9, `CLAUDE.md`, spec §12 (resultado).

- [ ] **Step 1:** `.venv/bin/legacy-extractor verificar clientes/La_Regional/salida FIANZAS --destino react --destino-dir clientes/La_Regional/react --build`.
  Esperado: diferencias de `Origen:` y las `pendiente-humano` de CONTFIAN; anotar cifras.
- [ ] **Step 2:** añadir los `Origen:` que falten en `manual/` de FIANZAS (comentarios, sin cambiar lógica) y repetir
  el paso 1. Esperado: solo quedan las `pendiente-humano` (CONTFIAN, decisión de Mario) y lo que dependa de la BD.
- [ ] **Step 3:** `verificar` de formstoreact para `MOD_CATEGORIES_FORM`, `MOD_CUSTOMERS_FORM` y `MOD_ORDERS`
  (`--destino apex --destino-dir clientes/formstoreact/apex`). Esperado en MOD_ORDERS: 31 `pendiente-ia` y 4
  `pendiente-humano`. Anotar; no corregir el piloto APEX en este plan.
- [ ] **Step 4:** `.venv/bin/legacy-extractor patrones proponer clientes/La_Regional/salida --destino-dir clientes/La_Regional/react`.
  Comprobar a mano que ningún archivo de `patrones/candidatos/` trae nombres de FIANZAS (`grep -ri` de los nombres
  de bloques y tablas del módulo).
- [ ] **Step 5: PUNTO DE CONTROL.** Mostrar a Mario la tabla de candidatos y esperar a que elija uno y apruebe
  `id`, `descripcion`, `destinos`, capa y, si hace falta, la firma ampliada.
- [ ] **Step 6:** editar el candidato elegido con lo aprobado y ejecutar
  `.venv/bin/legacy-extractor patrones promover <cid> --capa <capa>`; luego `.venv/bin/pytest -q`.
- [ ] **Step 7:** `.venv/bin/legacy-extractor clasificar clientes/La_Regional/salida` y comprobar que el patrón aparece en
  `clasificacion/RESUMEN.md` y que el % reconocido sube respecto de 12.1 (68,2 % triggers). Anotar la cifra.
- [ ] **Step 8:** borrar `patrones/candidatos/` no promovidos (no van a git; añadir `patrones/candidatos/` a
  `.gitignore`).
- [ ] **Step 9: Documentación.** `docs/flujo-migracion.md` (paso 6 y Aprender → hecho; diagrama sin flechas
  punteadas para ellos), `context.md` §6 (reglas de `verificar` y del ciclo de aprender), §8 (12d y 12f con cifras),
  §9, CLAUDE.md (comandos `verificar`, `patrones proponer|promover`; piezas `verificar.py`, `patrones/aprender.py`),
  spec §12 con el resultado de los pilotos.
- [ ] **Step 10:** `.venv/bin/pytest -q` → todo en verde; commit
  `git commit -m "Pasos 12d/12f: verificar y aprender; patrón <id> promovido desde FIANZAS"`.
- [ ] **Step 11:** detenerse y pedir aprobación del paso.
