# Guía para procesar el sistema de un cliente

Flujo completo, de los fuentes Oracle a la documentación y los manifiestos de migración.
Nada sale de las máquinas usadas: sin servicios en la nube, sin telemetría, sin IA.

## 1. Recibir los fuentes

Pedir **copias** de todos los módulos, con la misma estructura de carpetas que en producción:

| Tipo | Contenido |
|---|---|
| `.fmb` | formularios |
| `.mmb` | menús |
| `.olb` | bibliotecas de objetos |
| `.pll` | librerías PL/SQL |
| `.rdf` | reportes |
| BD (opcional) | acceso de solo lectura al diccionario de datos, o las instantáneas `.lxbd.json` generadas por el cliente |

Los `.fmx/.mmx/.plx/.rep` compilados no sirven. Guardar todo en `clientes/<cliente>/` (fuera de git).

## 2. Convertir (máquina con Oracle Forms/Reports)

Ver [VM_ORACLE_FORMS.md](VM_ORACLE_FORMS.md).

```bash
./convertir.sh --entrada /ruta/fuentes --salida /ruta/convertidos
```

Revisar en `manifest_conversion.json` los archivos con estado de error y sus logs en `logs/`.
Los `.rdf` solo se convierten donde haya Oracle Reports 12.2.1.x.

Sin máquina con Oracle se puede saltar este paso: `analizar` lee los binarios directamente
(confianza media o baja; los `.rdf` no se leen). Si se tienen ambos, poner binarios y XML juntos:
se fusionan y las diferencias quedan registradas como discrepancias.

## 3. Base de datos (opcional)

En una máquina con acceso a la BD (puede ser la del cliente), con un usuario de **solo lectura**
(`CREATE SESSION` + `SELECT ANY DICTIONARY` o `SELECT_CATALOG_ROLE`; sin ese privilegio se usan
las vistas `ALL_*` y se avisa):

```bash
export LX_DB_USER=... LX_DB_PASSWORD=... LX_DB_DSN=host:1521/servicio   # o en .env
legacy-extractor db-extraer --salida <convertidos>/bd --esquemas ESQ1,ESQ2
```

Solo ejecuta `SELECT`. Escribe un `<ESQUEMA>.lxbd.json` por esquema, ordenado y sin fechas.
Copiar esas instantáneas a la carpeta de entrada de `analizar`.

## 4. Analizar (Mac)

```bash
legacy-extractor todo --entrada clientes/<cliente>/convertidos --salida clientes/<cliente>/salida
```

`todo` informa qué tipos de archivo encontró y ejecuta `analizar`. Un archivo que falla no
detiene el proceso: queda en el resumen y en `reporte_ejecucion.json` (código de salida 1 si hubo
errores). Una segunda ejecución reutiliza la caché (`<salida>/.cache/`) y solo reprocesa los
archivos que cambiaron; `--sin-cache` (en `analizar`) reprocesa todo.

### Módulos funcionales

Sin configuración se propone una división automática por el grafo (formularios y reportes
conectados por navegación). Para fijarla, copiar `config/modulos.ejemplo.yaml`, ajustar los
patrones y volver a ejecutar:

```bash
legacy-extractor todo --entrada ... --salida ... --modulos clientes/<cliente>/modulos.yaml
```

Un módulo de la configuración que no recibe artefactos se avisa en el resumen.

## 5. Revisar la salida

| Ruta | Contenido |
|---|---|
| `modelo/` | modelo canónico JSON por artefacto + `indice.json` ([MODELO_CANONICO.md](MODELO_CANONICO.md)) |
| `grafo/grafo.json`, `grafo/grafo.dot` | dependencias entre artefactos, tablas y rutinas |
| `docs/INVENTARIO.md` | todos los artefactos, por tipo y módulo |
| `docs/COMPLEJIDAD.md` | índice relativo de complejidad (no son horas; pesos en `data/complejidad.yaml`) |
| `docs/RIESGOS.md` | riesgos de migración por nivel |
| `docs/PREGUNTAS_ABIERTAS.md` | lo que falta o no se pudo resolver: **revisar con el cliente** |
| `docs/artefactos/<tipo>/<id>.md` | ficha de cada artefacto con su código |
| `docs/modulos/<MOD>/REGLAS_DE_NEGOCIO.md` | reglas candidatas (deterministas, sin interpretar el código) |
| `migracion/manifiesto_<MOD>.json/.md` | entrada para migrar el módulo a NestJS + React |
| `reporte_ejecucion.json` | archivos procesados, errores, avisos, duración (único archivo con fechas) |

Comprobaciones:

```bash
legacy-extractor validar-modelo <salida>          # el modelo cumple el esquema
legacy-extractor comparar <salida_a> <salida_b>   # dos ejecuciones: deben ser idénticas
```

En `PREGUNTAS_ABIERTAS.md` aparecen, entre otros: formularios, librerías o tablas referenciados
que no están en la entrada (pedirlos al cliente o confirmar que son externos), rutinas que no
están en el catálogo de built-ins (agregarlas a `data/builtins.yaml` o a la entrada), artefactos
con confianza media/baja y campos no extraídos con su razón.

## 6. Iterar

1. Pedir al cliente lo que falta según `PREGUNTAS_ABIERTAS.md` y agregarlo a la entrada.
2. Ajustar `modulos.yaml`.
3. Volver a ejecutar `todo` (la caché hace que solo se procese lo nuevo).

## Confidencialidad

- Las carpetas `entrada/`, `salida/`, `clientes/`, `convertidos/` y `.env` están fuera de git.
- No copiar fuentes de un cliente a `tests/` sin su permiso y sin anonimizar.
- Las credenciales de BD solo por variables de entorno.
