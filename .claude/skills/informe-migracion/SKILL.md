---
name: informe-migracion
description: Redacta el informe técnico-ejecutivo de migración (alcance, riesgos y estimación) de un módulo de un cliente a partir de informes/<MÓDULO>/datos_informe.json generado por legacy-extractor. Usar cuando se pida "el informe del módulo X", "informe para el cliente" o "/informe-migracion <salida> <MÓDULO>".
---

# Informe técnico-ejecutivo de migración

Argumentos: `<salida> <MÓDULO>` o `<salida> CLIENTE`. `<salida>` es la carpeta de
`legacy-extractor todo`, por ejemplo `clientes/acme/salida`. Si falta alguno, pídelo y lista los
módulos disponibles (`ls <salida>/informes`).

Con `CLIENTE` se redacta el informe consolidado `INFORME_CLIENTE.md`, con todos los módulos (ver
la sección "Informe del cliente" al final). En ese modo, del cliente solo se lee
`resumen_cliente.json`.

## Confidencialidad (obligatorio, sin excepciones)

El código fuente del cliente nunca sale de su red. Solo puedes leer estos dos archivos:

- `<salida>/informes/<MÓDULO>/datos_informe.json`
- `<salida>/informes/resumen_cliente.json`

No leas, busques ni ejecutes comandos sobre nada más del cliente: `modelo/`, `docs/`,
`migracion/`, `grafo/`, `.cache/`, las fuentes (`.fmb`, `.pll`, `.rdf`, `.pld`, `.xml`,
`*.lxbd.json`) ni el `BORRADOR.md`. Si falta algún dato, escríbelo como pregunta abierta;
no lo busques en otro archivo.

## Reglas de contenido

1. **Cifras exactas.** Toda cifra (cantidades, puntos, horas, días) se copia del JSON. No
   calcules, redondees ni inventes cifras. Si una cifra no está en el JSON, no la des.
2. **Sin tecnologías destino.** No nombres plataformas, lenguajes ni frameworks destino (ni
   low-code ni web, ni productos concretos). Usa "la solución destino" o "la aplicación nueva".
   La comparación de tecnologías es una discusión posterior a esta presentación.
3. **Estimación con su aviso.** Presenta siempre el rango (mínimo – esperado – máximo) y copia
   `aviso_estimacion`. Explica que el esfuerzo es de construcción + actividades transversales +
   contingencia y que no incluye lo que el informe deja fuera del alcance.
4. **Trazabilidad.** Cada riesgo o afirmación técnica menciona el artefacto del que sale (su `id`).
5. **Español, tono profesional.** La sección 1 está escrita para gerencia (sin jerga). Las demás
   son técnicas.

## Estructura de `INFORME_<MÓDULO>.md`

1. **Resumen ejecutivo** (máximo media página): qué se migra, el tamaño, los 3 riesgos
   principales, el esfuerzo esperado en horas y días-persona con su rango, y las decisiones que
   se necesitan del cliente.
2. **Alcance**
   - Incluido: los artefactos por submódulo (`submodulos`) y por tipo (`resumen.por_tipo`).
   - Dependencias: `modulos_relacionados`. Lo que esté en `COMPARTIDO` se estima en su propio
     informe y debe migrarse antes. `NO_EN_LA_ENTRADA` significa que hay referencias que no
     están en el análisis y deben confirmarse.
   - Fuera de alcance: los otros módulos, la migración de datos históricos más allá de lo
     estimado en `datos_y_despliegue`, la infraestructura y las licencias.
3. **Situación actual**: tamaño (artefactos, líneas de PL/SQL, reglas de negocio candidatas),
   distribución de la complejidad (`resumen.por_nivel`) y los artefactos de nivel alto o muy alto.
4. **Riesgos técnicos**: agrupados por nivel, con la descripción, los artefactos afectados y la
   mitigación genérica, sin nombrar tecnologías. Incluye los `builtins` de riesgo alto.
5. **Estimación**
   - Tabla por concepto: construcción, cada actividad transversal con su porcentaje,
     contingencia y total.
   - Tabla por submódulo, si los hay.
   - Supuestos: el texto de `aviso_estimacion` y una jornada de `horas_por_dia` horas.
6. **Preguntas abiertas para el cliente**: `preguntas_abiertas`, agrupadas y redactadas como
   preguntas.
7. **Próximos pasos**: validar el alcance, responder las preguntas, calibrar la estimación y
   pasar a la discusión de tecnología.

Escribe el archivo en `<carpeta del cliente>/informes/INFORME_<MÓDULO>.md`, la carpeta padre de
`<salida>`, por ejemplo `clientes/acme/informes/`. No lo escribas dentro de `<salida>`, porque
cada ejecución la borra y la reescribe.

Al terminar, revisa el texto: cada cifra debe estar en el JSON y no debe aparecer ningún nombre de
tecnología destino.

## Informe del cliente (`CLIENTE`)

Fuente: solo `<salida>/informes/resumen_cliente.json`. Aplican las mismas reglas de
confidencialidad y contenido. Escribe `<carpeta del cliente>/informes/INFORME_CLIENTE.md` con:

1. **Resumen ejecutivo**: cuántos módulos hay, el esfuerzo total (`total`, con su rango) y los
   módulos de mayor esfuerzo y de mayor riesgo.
2. **Mapa de módulos**: una tabla con artefactos, puntos, líneas de PL/SQL, riesgos alto/medio,
   preguntas y horas (mínimo – esperado – máximo) de cada módulo, más la fila del total.
3. **Orden sugerido**: primero `COMPARTIDO` (base común); después los módulos por esfuerzo y
   riesgo; `NAVEGACION` al integrar; `SIN_REFERENCIAS` se confirma con el cliente antes de migrarlo.
   Es una propuesta y se presenta como tal.
4. **Estimación total**: tabla por concepto con `total` (construcción, transversales, contingencia,
   horas y días-persona) y el aviso.
5. **Próximos pasos**: los informes por módulo (`INFORME_<MÓDULO>.md`), validar el alcance,
   calibrar la estimación y la discusión de tecnología.
