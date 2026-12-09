# legacy-extractor

Extracción y documentación **determinista** de sistemas Oracle Forms/Reports, sin IA y sin
conexión a internet. Genera un modelo canónico JSON versionado, documentación en español y
manifiestos de migración por módulo funcional (NestJS + React). No migra código.

Dos fases:

- **convertir** (máquina con Oracle Forms/Reports, x86_64, solo Python estándar ≥ 3.6):
  `.fmb/.mmb/.olb` → XML (frmf2xml), `.pll` → `.pld` (frmcmp_batch), `.rdf` → XML (rwconverter).
- **analizar** (Mac, Python ≥ 3.11): XML, `.pld`, binarios y, opcionalmente, instantáneas de la
  base de datos → modelo, grafo, documentación y manifiestos.

## Uso rápido

```bash
python3.13 -m venv .venv && .venv/bin/pip install -e ".[test]"

# en la máquina con Oracle (o saltar: analizar lee también los binarios, con menos confianza)
convert/convertir.sh --entrada <fuentes> --salida <convertidos>

# opcional: diccionario de datos (LX_DB_USER, LX_DB_PASSWORD, LX_DB_DSN en .env)
.venv/bin/legacy-extractor db-extraer --salida <convertidos>/bd --esquemas A,B

.venv/bin/legacy-extractor todo --entrada <convertidos> --salida <salida> [--modulos modulos.yaml]
.venv/bin/legacy-extractor validar-modelo <salida>
.venv/bin/legacy-extractor comparar <salida_a> <salida_b>
.venv/bin/pytest -q
```

## Comandos

| Comando | Qué hace |
|---|---|
| `convertir` | ejecuta `convert/convertir.py` (requiere Oracle Forms/Reports) |
| `analizar` | modelo canónico + grafo + docs + manifiestos; `--modulos`, `--sin-cache` |
| `todo` | detecta los tipos de archivo de la entrada y ejecuta `analizar` |
| `db-extraer` | instantánea `<ESQUEMA>.lxbd.json` del diccionario de datos (solo SELECT) |
| `validar-modelo` | valida los JSON contra el esquema canónico |
| `comparar` | diferencias entre dos salidas (modelo, grafo, docs, migración) |
| `esquema` | regenera `schema/canonical-<versión>.schema.json` |

`lx` es un alias de `legacy-extractor`.

## Salida

```
<salida>/
  modelo/        JSON por artefacto + indice.json (esquema canónico)
  grafo/         grafo.json, grafo.dot
  docs/          INVENTARIO, COMPLEJIDAD, RIESGOS, PREGUNTAS_ABIERTAS, artefactos/, modulos/
  migracion/     manifiesto_<MÓDULO>.json / .md
  reporte_ejecucion.json   (único archivo con fechas)
  .cache/        resultados por sha256 (reanudable)
```

Idempotente: dos ejecuciones con la misma entrada producen los mismos bytes (salvo
`reporte_ejecucion.json`). Un archivo que falla no detiene el proceso.

## Documentación

- [docs/INSTALACION_MACOS.md](docs/INSTALACION_MACOS.md): instalación, configuración, BD local, rendimiento.
- [docs/VM_ORACLE_FORMS.md](docs/VM_ORACLE_FORMS.md): máquina con Oracle Forms y fase convertir.
- [docs/GUIA_CLIENTE.md](docs/GUIA_CLIENTE.md): flujo completo con el sistema de un cliente.
- [docs/MODELO_CANONICO.md](docs/MODELO_CANONICO.md): estructura del JSON.
- [docs/LIMITACIONES.md](docs/LIMITACIONES.md): lo que no se hace o no se verificó.
- [context.md](context.md): decisiones técnicas, hechos verificados de las herramientas Oracle y estado.
