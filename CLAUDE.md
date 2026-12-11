# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Fuente de verdad

`context.md` contiene los objetivos del proyecto, las restricciones no negociables, los hechos verificados de las herramientas Oracle (§5), las decisiones técnicas (§6), los datos de prueba (§7), el plan por pasos (§8) y el estado actual (§9). Léelo antes de empezar cualquier paso y actualiza §9 (y cualquier sección afectada) al cerrar un paso.

## Comandos

```bash
python3.13 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/pytest -q                                        # todas las pruebas
.venv/bin/pytest -q tests/test_pipeline.py::test_idempotente_y_cache   # una sola prueba
.venv/bin/legacy-extractor --help                          # CLI (alias: lx)
.venv/bin/legacy-extractor todo --entrada <carpeta> --salida <carpeta> [--modulos config/modulos.yaml]
.venv/bin/legacy-extractor validar-modelo <salida>
.venv/bin/legacy-extractor comparar <salida_a> <salida_b>  # diferencias entre dos ejecuciones (verifica idempotencia)
.venv/bin/legacy-extractor esquema                         # regenera schema/canonical-<ver>.schema.json
.venv/bin/legacy-extractor db-extraer --salida <carpeta> --esquemas A,B   # instantánea <ESQ>.lxbd.json (LX_DB_* en .env)
docker compose --env-file .env -f docker/compose.yaml up -d             # BD Oracle local (1522) + ORDS/APEX (8080)
.venv/bin/legacy-extractor cobertura <salida>/modelo/formulario/<F>.json <TRAZABILIDAD.md>   # trazabilidad completa
.venv/bin/legacy-extractor verificar <salida> <MÓD> --destino react|apex --destino-dir clientes/<c>/<destino> [--build]
.venv/bin/legacy-extractor patrones proponer <salida> --destino-dir clientes/<c>/<destino>   # candidatos en patrones/candidatos/
.venv/bin/legacy-extractor patrones promover <cid> --capa base|acselx                        # aprobación humana → catálogo
docker/apex/instalar_apex.sh <apex_26.2.zip>                           # instala APEX + workspace LX_MIGRA (idempotente)
# App React + NestJS local (referencia o cliente): ver docs/guia-react-local.md
scripts/apex.sh  subir <cliente> | bajar | estado   # APEX de clientes/<cliente>/apex (uno a la vez)
scripts/react.sh subir <cliente> | bajar | estado   # React de clientes/<cliente>/react/aplicacion (uno a la vez)
```

No hay linter configurado. Después de cualquier cambio en `model.py`, ejecuta `legacy-extractor esquema`: `test_esquema_publicado_esta_al_dia` falla si el esquema publicado está desactualizado.

Las pruebas que usan muestras XML reales de Oracle leen `LX_MUESTRAS_XML` (por defecto `../muestras-xml`, resuelta contra la raíz del proyecto) y deben hacer `pytest.skip` con un mensaje claro si la carpeta no existe o está vacía: nunca fallar ni dejar rutas de muestras escritas en el código.

## Arquitectura

Dos fases:

- **convertir** (`convert/`, se ejecuta en una máquina con Oracle Forms/Reports, solo biblioteca estándar): `.fmb/.mmb/.olb` → XML con frmf2xml, `.pll` → `.pld`, `.rdf` → XML con rwconverter. Implementada en `convert/convertir.py` (paso 2): compatible con Python 3.6 (el de la VM), sin dependencias; probada en Mac con herramientas falsas (`tests/test_convertir.py`) y en la VM con frmf2xml/frmcmp_batch reales. La VM de pruebas del usuario es `ssh forms-vm` (Forms 12.2.1.19 Standalone Builder, sin Reports ni BD; el runtime de Forms 12.2.1.4 aparte).
- **analizar** (`src/legacy_extractor/`, en la Mac): entradas → modelo canónico JSON → documentación y manifiestos.

Piezas implementadas hasta ahora:

- `model.py`: modelo canónico en pydantic, `SCHEMA_VERSION`. Todo nodo hereda de `Elemento` (lleva `origen`, `confianza` alta/media/baja, `no_extraido` + razón, `discrepancias`). Los artefactos de nivel superior (`Formulario`, `Menu`, `Libreria`, `Reporte`, `BibliotecaObjetos`, `ObjetoBD`) forman una unión discriminada por `tipo`, envuelta en `DocumentoArtefacto`. Los modelos rechazan campos desconocidos. **Las claves del JSON van en español** (decisión del paso 0).
- `pipeline.py`: `descubrir` (recursivo, orden estable, omite carpetas ocultas) → `clasificar` (por extensión; los `.xml` sin sufijo reconocible se identifican por el elemento raíz) → protocolo `Extractor` (`nombre`, `version`, `tipos_archivo`, `extraer()`), registrado en `EXTRACTORES` → caché por sha256 en `<salida>/.cache/` (la clave incluye nombre y versión del extractor y `SCHEMA_VERSION`; sube la `version` del extractor cuando cambie su salida) → los `id` duplicados se fusionan con `merge.fusionar` → `escribir_modelo` borra y reescribe `<salida>/modelo/` → `reporte_ejecucion.json` (único lugar donde se permiten marcas de tiempo).
- `cli.py`: subcomandos con argparse; `convertir` ejecuta `convert/convertir.py`; `db-extraer` llama a `extractors/db.py`.
- `extractors/forms_xml.py` (paso 3): XML de frmf2xml → `Formulario`/`Menu`/`BibliotecaObjetos`. Las propiedades omitidas por frmf2xml salen de `DEFECTOS` (verificada con `frmf2xml DUMP=ALL`; si cambia, comprobar con `test_dump_all_equivale_a_dump_overridden`). Atributos leídos por nombre local.
- `extractors/pld.py` (paso 4): `.pld` de `frmcmp_batch script=YES` → `Libreria`. Las unidades se delimitan contando bloques sobre tokens (las líneas vacías no separan de forma fiable); formato verificado en `context.md` §5.
- `extractors/reports_xml.py` (paso 5): XML de rwconverter → `Reporte`. Formato SUPUESTO (sin Reports en la VM); fixture sintético en `tests/fixtures/sinteticos/reportes/`.
- `extractors/db.py` (paso 6): `db-extraer` (única parte con red, oracledb thin, solo SELECT, DBA_* o ALL_*) escribe `<ESQUEMA>.lxbd.json` determinista; `ExtractorBd` (sin red) lo convierte en `ObjetoBD` (id `objeto_bd:<tipo_objeto>:<ESQ>.<NOMBRE>`). Fixtures reales en `tests/fixtures/bd/` desde la BD de `docker/` (semillas AWS + `docker/sql/sinteticos.sql`); `test_bd_viva_coincide_con_fixtures` se omite si la BD no está levantada.
- `plsql/lexer.py` + `plsql/analyzer.py` + `plsql/unidades.py` (delimitación de unidades y variables de paquete): tokens → `Hallazgo`s; el catálogo de built-ins está en `data/builtins.yaml` (se amplía sin tocar código).
- `extractors/ros.py` + `extractors/binario.py` (paso 7): lector del formato binario ROS (.fmb/.mmb/.olb/.pll; formato en el docstring de `ros.py` y `context.md` §5) y extractor que arma un árbol con las etiquetas de frmf2xml y reutiliza `forms_xml` (`fuente=binario`). Solo propiedades de `PROPIEDADES` (verificadas con el formulario sonda `fuente/SONDA_FORM.xml` y las muestras); un código sin traducción deja el atributo vacío y va a `no_extraido`. Para mapear una propiedad nueva: agregarla a la sonda, `frmxml2f` + `frmf2xml` en la VM, comparar registros. `.rdf` no se lee.
- `herencia.py`: tras fusionar, copia a los triggers/unidades con `hereda_de` (objetos subclasificados) el código del formulario padre, o deja `no_extraido`; el código heredado no suma complejidad en el hijo. Detalle en `context.md` §6.
- `merge.py` (paso 7): fusión campo a campo de artefactos con el mismo `id` (base = mayor confianza; diferencias como `Discrepancia`). `test_binario.py` mide la precisión binario vs XML (`$LX_MUESTRAS_BIN`, por defecto `../muestras-bin`).
- `analysis/riesgos.py` (paso 6): `Artefacto.riesgos`, recalculados en cada ejecución tras resolver duplicados (no van en la caché): hallazgos agrupados por categoría + reglas de estructura (transacción multibloque, roles de menú, reporte complejo, código envuelto, objeto inválido, DEFAULT USER).
- `analysis/grafo.py`, `analysis/complejidad.py`, `analysis/modulos.py`, `render.py` + `templates/*.j2` (paso 8): tras escribir `modelo/`, `analizar` genera `grafo/`, `docs/`, `migracion/` e `informes/` (se borran y reescriben; no van en la caché ni en el esquema). Pesos/umbrales en `data/complejidad.yaml`; módulos con `--modulos` (`config/modulos.ejemplo.yaml`) o propuesta automática por grafo. Las plantillas reciben dicts preparados en `render._Datos`; `StrictUndefined` hace fallar una variable mal escrita. Detalle y heurísticas en `context.md` §6.
- Paso 10: `analysis/estimacion.py` + `data/estimacion.yaml` (horas SUPUESTO), submódulos en `modulos.yaml`, `informes/` (por módulo y `resumen_cliente`, sin código fuente ni nombres de tecnologías destino) y la skill `.claude/skills/informe-migracion` (el agente solo lee `informes/`). No agregar código ni valores del código a `render._Datos.informe`: lo vigila `test_informes_sin_codigo_fuente`.
- Paso 9: `tests/test_robustez.py` (entrada sucia con los extractores reales), `tests/generador.py` + `tests/test_rendimiento.py` (`LX_RENDIMIENTO_N`). Los recorridos del modelo usan `model.hijos` (rápido; no iterar modelos pydantic con `for campo, valor in nodo`). Documentación de usuario en `docs/`.
- Golden en `tests/golden/`: tras un cambio intencional de salida, `LX_ACTUALIZAR_GOLDEN=1 .venv/bin/pytest -q tests/test_forms_xml.py` y revisar el diff. Sube `ExtractorFormsXml.version` si cambia la salida (invalida la caché).

- Paso 12b (clasificación por patrones): `patrones/firma.py` (plantillas de tokens sobre el lexer, coincidencia estricta), `patrones/catalogo.py` (capas cliente → acselx → base, `desactivar.yaml`, validación que detiene antes de procesar), `patrones/clasificar.py` + subcomando `clasificar <salida> [--catalogo] [--cliente clientes/<c>/config]` → `<salida>/clasificacion/` (`<FORM>.json` por id de `cobertura`, `resumen.json`, `RESUMEN.md`). El catálogo vive en `patrones/` (raíz): plantillas abstractas sin nombres de tablas, mensajes ni código de clientes; cada patrón nuevo necesita `patrones/pruebas/<id>/` (lo exige `test_patrones`). Subir `version` del patrón si cambia lo que reconoce. Detalle en `context.md` §6.

- Paso 12c (planificar y generar): `generacion/plan.py` + subcomando `planificar <salida> [--cliente]` → `<salida>/plan/<FORM>.json` (neutral; estado por id de `cobertura`: generado / pendiente_ia / pendiente_humano; `clientes/<c>/config/generacion.yaml` con `bloques_estandar` y `bloques_humano`). `generacion/emisores/react.py` + `generacion/plantillas/react/` + subcomando `generar <salida> <MÓDULO|FORM> --destino react --destino-dir clientes/<c>/react`: reescribe todo `generado/` y crea `manual/<form>/reglas.ts` solo si falta (nunca se sobrescribe). Fixture `tests/fixtures/generacion/`; pruebas `test_planificar`, `test_generar`. Detalle en `context.md` §6.

- Destino APEX: `generacion/comun.py` (lo común a los emisores; golden React en `tests/golden/generar_react/`) + `generacion/emisores/apex.py` + `generacion/plantillas/apex/*.j2` + `generar … --destino apex --destino-dir clientes/<c>/apex`: listado + modal por bloque (clave ROWID), menú y LOV reescritos siempre; `<MÓDULO>/sql/<mod>_<form>_manual_pkg.sql` y páginas `<base>+50..99` nunca se tocan. Prueba `test_generar_apex` (`apex validate` real si hay SQLcl en `LX_SQLCL`). Las skills `migrar-react`/`migrar-apex` parten de `planificar` + `generar` y resuelven solo `TAREAS_IA.json`.

- Pasos 12d/12f (verificar y aprender): `verificar.py` (cobertura, tareas, `pendiente-humano` = diferencia, archivos del manifiesto, `Origen: <id>` en `manual/`, rutas citadas, sombra leída; `VERIFICACION.md/.json`, salida 0/1/2) y `patrones/aprender.py` (`proponer`: forma normalizada de lo resuelto a mano → candidato con firma y caso sintéticos, nada del cliente; `promover`: prueba en copia del catálogo con todos los casos y mueve a `<capa>/aprendidos/`; `probar_caso` lo usa `test_patrones`). Detalle en `context.md` §6.

- Paso 12e (extracción a paquetes): `generacion/paquetes.py` (puro: `traducir_errores`, `nombre_corto`, `extraer` → `LX_<FORM>.pks/.pkb`, `cargar_bd`) llamado desde `planificar` si `generacion.yaml` trae `extraer_paquetes: true` (desactivado por defecto) → `<salida>/plan/paquetes/`, `paquete`/`paquete_descartado` por elemento y `plan["paquete"]`. `generar` (los dos destinos) copia el paquete a `<MÓD>/sql/` (`manifiesto["paquetes_bd"]`) y pasa `paquete` a `TAREAS_IA.json`; `scripts/apex.sh` compila `.pks/.pkb` antes que `.sql`. `sombra/lx_paquetes.py <salida> <FORM>` compila y prueba la equivalencia (conexión `LX_PAQUETES_USUARIO/CONTRASENA/ESQUEMA`, por defecto `LX_SOMBRA_*`). Fixture `tests/fixtures/paquetes/`, golden `tests/golden/paquetes/`; las pruebas en vivo usan SYSTEM (`LX_DB_ADMIN_PASSWORD`) sobre `LX_SINT` y se omiten sin BD. Detalle en `context.md` §6.

- Paso 11 (migración a APEX con skills): `cobertura.py` + subcomando `cobertura <modelo.json> <TRAZABILIDAD.md>` (ids del formulario/menú vs primera celda entre comillas invertidas; 0/1/2). `apex/` es el motor (guía, `referencia/` con equivalencias, convenciones, seguridad y la app 900 exportada en APEXlang + `LEEME.md` con lo aprendido del lenguaje, `plantillas/`); `react/` reservado; skill `.claude/skills/migrar-apex`. Entorno: `docs/guia-apex-local.md` (APEX 26.2 en `lx-oracle`, que usa la imagen **completa** `gvenzl/oracle-free:23`; ORDS en `lx-ords`; SQLcl en `/Users/3shumac/Documents/apps/oracle/sqlcl/bin/sql`). `tests/test_motor_apex.py` comprueba archivos, frontmatter y rutas citadas por la skill y la guía.

Los módulos planificados (extractors/, plsql/ con lexer propio, merge.py, analysis/, render/ + plantillas jinja2, data/*.yaml) y su número de paso están en `context.md` §4 y §8.

Las pruebas usan `ExtractorFalso` de `tests/conftest.py` para probar la canalización sin formatos Oracle.

## Reglas obligatorias (de context.md §2)

- El extractor: determinista, sin IA, sin red (salvo la BD opcional del cliente mediante las variables `LX_DB_*`), sin telemetría, nada que genere gastos.
- Salida idempotente (sin marcas de tiempo en `modelo/`) y reanudable (caché).
- Un archivo que falla nunca detiene la ejecución: se registra y se continúa.
- Nunca inventar datos: lo no extraído se marca con `no_extraido` + razón. El comportamiento no verificado de herramientas Oracle se marca `SUPUESTO:` en código y documentación.
- Documentación, mensajes y comentarios en español; los identificadores de código pueden ir en inglés.
- Toda dependencia nueva requiere aprobación del usuario (aprobadas: pydantic, lxml, oracledb thin, jinja2, PyYAML, pytest). Preguntar antes de descargar archivos o instalar software.
- `../sample-oracleforms-to-angular-main` y `../formstoreact` son de solo lectura. Las carpetas de clientes (`entrada/`, `salida/`, `clientes/`, `convertidos/`) y `.env` quedan fuera de git.
- No afirmar que algo funciona sin haberlo ejecutado. Detenerse al final de cada paso del plan y esperar aprobación.
