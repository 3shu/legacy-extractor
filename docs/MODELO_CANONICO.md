# Modelo canónico

Representación JSON, independiente de la fuente, de todo lo extraído de un sistema Oracle
Forms/Reports. Es la base de la documentación, del grafo y de los manifiestos, y la entrada
para migrar.

- Definición: `src/legacy_extractor/model.py` (pydantic).
- Esquema publicado: `schema/canonical-<versión>.schema.json` (JSON Schema; se conservan las
  versiones anteriores). Versión actual: **1.3.0**.
- Validar una salida: `legacy-extractor validar-modelo <salida>`.

## Reglas

- **Claves en español.** Los modelos rechazan campos desconocidos.
- **Nunca se inventa**: un dato que no se pudo obtener queda en `null` (o lista vacía) y, si
  importa, se anota en `no_extraido` con su razón.
- **Sin marcas de tiempo**: la misma entrada produce los mismos bytes. Las fechas solo están en
  `reporte_ejecucion.json`, fuera de `modelo/`.
- **Versionado semántico** (`schema_version`): campo nuevo opcional = versión menor; renombrar,
  quitar o cambiar el tipo de un campo = versión mayor. `validar-modelo` acepta la misma versión mayor.

## Archivos

```
modelo/
  indice.json                      lista de artefactos: id, tipo, nombre, archivo_modelo,
                                   archivos_origen, fuentes_usadas, confianza
  formulario/<NOMBRE>.json         un DocumentoArtefacto por archivo:
  menu/ libreria/ reporte/           {"schema_version": "1.3.0", "artefacto": {...}}
  biblioteca_objetos/ objeto_bd/
```

## Artefactos

Unión discriminada por `tipo`. Todos tienen `id` estable `<tipo>:<NOMBRE>`, `fuentes_usadas`,
`version_herramienta_oracle` y `riesgos`.

| `tipo` | Origen | Contenido principal |
|---|---|---|
| `formulario` | `.fmb` (frmf2xml o binario) | parámetros, librerías adjuntas, ventanas, canvas, bloques → ítems → triggers, relaciones, LOVs, grupos de registros, triggers, unidades de programa, alertas, atributos visuales, timers, objetos de reporte, `modulo_menu` |
| `menu` | `.mmb` | menú principal, submenús → ítems (comando, código, roles, formularios llamados), roles, `usa_seguridad`, código de inicio, unidades |
| `biblioteca_objetos` | `.olb` | pestañas, objetos (`TIPO:NOMBRE`), unidades de programa |
| `libreria` | `.pll` (`.pld` o binario) | unidades de programa, librerías adjuntas, `adjuntada_por` (lo llena el análisis) |
| `reporte` | `.rdf` (XML de rwconverter, formato SUPUESTO) | parámetros, consultas, grupos → columnas (base, fórmula, resumen, placeholder), enlaces, triggers, unidades, layout jerárquico, salida |
| `objeto_bd` | instantánea `.lxbd.json` | `esquema`, `tipo_objeto`, estado, código, columnas, restricciones, tabla del trigger, dependencias. Id: `objeto_bd:<tipo_objeto>:<ESQ>.<NOMBRE>` |

## Campos comunes (`Elemento`)

Todo nodo con nombre (artefacto, bloque, ítem, trigger, unidad...) lleva:

| Campo | Significado |
|---|---|
| `nombre` | nombre en Oracle |
| `origen` | `fuente` (`xml_oficial`, `pld`, `xml_reportes`, `bd`, `binario`), `archivo` (relativo a la entrada, con `/`), `sha256`, `linea` |
| `confianza` | `alta` (XML oficial, .pld, BD), `media` (binario 12.2.x, XML recuperado o con codificación dudosa), `baja` (binario de otra versión) |
| `no_extraido` | `[{campo, razon}]`: lo que se sabe que falta |
| `discrepancias` | `[{campo, fuente_elegida, valor_elegido, fuente_descartada, valor_descartado}]` cuando dos fuentes del mismo artefacto difieren |

## Código y hallazgos

Cada bloque de PL/SQL (trigger, unidad, fórmula, código de menú...) es un `Codigo`:
`texto` (saltos de línea `\n`), `lineas`, `linea_inicio_archivo` y `hallazgos`.

Un `Hallazgo` es un uso detectado por el analizador PL/SQL (por tokens, sin interpretar):
`categoria`, `simbolo`, `acceso` (lectura/escritura), `argumentos`, `propiedad`, `valor`,
`linea`, `columna` (relativas al bloque) y `riesgo`.

Categorías: `variable_global`, `variable_system`, `parametro`, `referencia_item`, `navegacion`,
`lista_parametros`, `interfaz_dinamica`, `transaccion`, `consulta`, `sql_dinamico`,
`grupo_registros`, `control_errores`, `mensaje`, `alto_riesgo`, `sesion_bd`, `seguridad`,
`bloqueo`, `estado_paquete`, `builtin`, `llamada` (rutina no built-in: se resuelve en el grafo)
y `desconocido` (nombre sin calificar fuera del catálogo `data/builtins.yaml`).

## Riesgos

`Artefacto.riesgos` se recalcula en cada ejecución (no se guarda en caché): `tipo`, `nivel`
(alto/medio/bajo), `descripcion`, `evidencias`.

Tipos: `sesion`, `estado_paquete`, `bloqueo`, `seguridad`, `alto_riesgo`, `sql_dinamico`
(agrupan hallazgos), `transaccion_multibloque`, `seguridad_menu`, `reporte_complejo`,
`codigo_envuelto`, `objeto_invalido`.

## Fuera del modelo

Grafo, complejidad, módulos, documentación y manifiestos son análisis derivados: se recalculan
en cada ejecución desde el modelo y no forman parte del esquema. El manifiesto lleva su propio
`formato_manifiesto` ("1").
