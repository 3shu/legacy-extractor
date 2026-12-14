# Limitaciones conocidas

Lo que la herramienta no hace, lo que hace de forma aproximada y lo que aún no se verificó con
datos reales. Las marcas `SUPUESTO:` en el código señalan comportamiento de Oracle no verificado.

## Sin verificar con datos reales

| Tema | Estado | Qué hacer al tener el dato |
|---|---|---|
| XML de **rwconverter** (reportes) | Formato completo SUPUESTO: no hay Reports en la VM; fixture escrito a mano (`tests/fixtures/sinteticos/reportes/SINT_REP.xml`) | Con el primer XML real: comparar etiquetas y atributos, ajustar `extractors/reports_xml.py`, quitar los `SUPUESTO` confirmados, regenerar golden (pasos en `context.md` §9) |
| XML de frmf2xml de **Forms 11g y 14c** | Solo se probó 12.2.1.4; `version_legible` para otras versiones es SUPUESTO | Agregar muestras a `LX_MUESTRAS_XML` y documentar diferencias |
| `.mmb`, `.olb`, `.pll` reales de un cliente | Cubiertos por sintéticos pasados por las herramientas reales, no por sistemas reales | Revisar `no_extraido` y discrepancias del primer cliente |
| Diccionario de datos 11g/12c/19c | Probado en Oracle Free 23; vistas, `LONG` y `SEARCH_CONDITION` pueden variar | Ejecutar `db-extraer` contra cada versión |
| Usuario de BD con solo `ALL_*` | Implementado, no probado | — |
| `convertir.ps1` en Windows | No probado (sin Windows con Forms) | — |
| `rwconverter` con `userid` | No se sabe si lo necesita para rdf→xml | `LX_RW_USERID` opcional |

## Extractor de binarios (sin Oracle)

El formato ROS se obtuvo por ingeniería inversa (`extractors/ros.py`, `context.md` §5). Con el
XML oficial como referencia, las muestras dan 0 diferencias en 12.2.1.4, pero:

- Confianza **media** en 12.2.x, **baja** en otras versiones.
- Solo se decodifican las propiedades verificadas; las demás van a `no_extraido`.
- No se extraen: presentación, herencia de clases de propiedad y de `.olb`, valor inicial de
  ítems de lista, librerías adjuntas de `.pll`.
- **Los `.rdf` no se leen** (mismo contenedor, otra estructura, sin muestra con licencia).
- Sin verificar: enumeraciones de 10g/11g fuera de las vistas, flujo de objetos no contiguo en
  módulos muy grandes, índice de código de 2 bytes (>255 objetos), juegos de caracteres
  distintos de 1/560/873.

## Analizador PL/SQL

- Por tokens, sin árbol sintáctico: no interpreta el código ni sigue el flujo.
- Solo toma la primera tabla de cada consulta; las tablas de bloques, LOV y reportes se leen con
  expresiones regulares FROM/JOIN y no ven tablas separadas por coma.
- `desconocido` = nombre sin calificar que no está en `data/builtins.yaml` (puede ser una rutina
  de BD legítima: agregarla al catálogo o incluir la BD en la entrada).
- Un ítem pasado como argumento a una rutina externa se marca con acceso desconocido (puede ser OUT).

## Codificación

- XML de frmf2xml con `U+FFFD`: los caracteres se perdieron al convertir (locale no UTF-8). Los
  campos afectados quedan `null` + `no_extraido` y el artefacto en confianza media. Solución:
  volver a convertir con `convertir.py`.
- XML cuyos bytes no corresponden a la codificación declarada y `.pld` no UTF-8: se leen como
  WE8MSWIN1252 (SUPUESTO), confianza media + `no_extraido` `codificacion`. Un juego de caracteres
  distinto (p. ej. árabe AR8MSWIN1256) se leerá mal: volver a convertir con `NLS_LANG=…AL32UTF8`.

## Análisis derivados

- **Complejidad**: índice relativo para ordenar, no horas. Pesos en `data/complejidad.yaml` sin
  calibrar con un sistema real.
- **Estimación**: `factor_asistida` calibrado con un solo módulo (4 formularios, desvío ±13 %); menús,
  librerías propias, reportes y la tabla tradicional siguen SUPUESTO.
- **Módulos automáticos**: heurística por componentes conexos de navegación; un objeto usado por
  un módulo y por algo que solo se resuelve después puede quedar en ese módulo. Fijar con
  `--modulos`.
- **Reglas de negocio**: candidatas deterministas (triggers de validación, obligatorios,
  restricciones...), no una interpretación del código.
- Resolución de nombres en el grafo por nombre en mayúsculas sin ruta ni extensión; una tabla sin
  esquema con varios candidatos queda sin resolver (pasa a `PREGUNTAS_ABIERTAS.md`).

## Escala

Todo el modelo se mantiene en memoria. Medido con un sistema sintético: ~1,3 MB y ~13 ms por
formulario de 200 ítems, lineal (1000 formularios: 1,3 GB y 13 s en un M4 Pro). Un sistema con
decenas de miles de formularios grandes necesitaría procesar por partes (ver el comentario
`ponytail:` en `pipeline.analizar`).

## Robustez

Un archivo vacío, truncado, ajeno o dañado no detiene la ejecución: queda como error en el
resumen y en `reporte_ejecucion.json`, y el código de salida es 1. Un XML dañado que lxml puede
recuperar se usa con confianza media y `no_extraido` `xml`. Un enlace simbólico roto se registra
como error. Las carpetas ocultas (`.algo/`) se ignoran.
