# Flujo de migración: de Oracle Forms a APEX / React

Recorrido completo de un cliente, desde los binarios `.fmb` hasta la app levantada en local. Estado al
2026-12-10 (rama `paso-12c`). 

```mermaid
flowchart TD
    F[".fmb / .mmb / .olb / .pll / .rdf<br/>clientes/&lt;c&gt;/fuentes/"]
    BDC[("BD del cliente<br/>.dmp importado en lx-oracle")]

    subgraph VM["VM con Oracle Forms (ssh forms-vm)"]
        C0["0 · convertir<br/>convert/convertir.py<br/>frmf2xml · frmcmp_batch script=YES"]
    end

    subgraph MAC["Mac · legacy-extractor (determinista, sin IA)"]
        CV["convertidos/<br/>*_fmb.xml · *.pld"]
        DB["db-extraer<br/>convertidos/bd/&lt;ESQ&gt;.lxbd.json"]
        A1["1 · todo / analizar<br/>salida/modelo · grafo · docs · migracion · informes"]
        A2["2 · clasificar<br/>salida/clasificacion/ (catálogo patrones/)"]
        A3["3 · planificar<br/>salida/plan/&lt;FORM&gt;.json<br/>generado · pendiente_ia · pendiente_humano"]
    end

    F --> C0 --> CV --> A1
    BDC --> DB --> A1
    A1 --> A2 --> A3
    A1 -.-> INF["informe-migracion (skill)<br/>alcance, riesgos, estimación"]

    subgraph R["Rama React + NestJS"]
        R4["4 · generar --destino react<br/>react/&lt;MÓD&gt;/generado/ · TAREAS_IA.json<br/>manual/&lt;form&gt;/reglas.ts"]
        R5["5 · migrar-react (skill IA)<br/>solo TAREAS_IA.json → manual/&lt;form&gt;/reglas.ts"]
        R6["6 · verificar<br/>VERIFICACION.md · sombra · navegador"]
        R7["scripts/react.sh subir &lt;cliente&gt;"]
        R4 --> R5 --> R6 --> R7
    end

    subgraph AP["Rama APEX 26.2"]
        P4["4 · generar --destino apex<br/>páginas listado + modal · TAREAS_IA.json<br/>&lt;mod&gt;_&lt;form&gt;_manual_pkg.sql"]
        P5["5 · migrar-apex (skill IA)<br/>manual_pkg · páginas base+50..99"]
        P6["6 · verificar<br/>VERIFICACION.md · apex validate · navegador"]
        P7["scripts/apex.sh subir &lt;cliente&gt;"]
        P4 --> P5 --> P6 --> P7
    end

    A3 --> R4
    A3 --> P4
    R6 --> H["Revisión humana<br/>contra el Forms de la VM"]
    P6 --> H
    H --> L["aprender: patrones proponer → revisión → promover"]
    L --> A2
```

Las flechas punteadas son conexiones opcionales.

## Pasos

| # | Paso | Dónde | Comando / pieza | Entra | Sale | Estado |
|---|---|---|---|---|---|---|
| 0 | Convertir | VM Forms | `convert/convertir.py` (`legacy-extractor convertir`) | `.fmb/.mmb/.olb/.pll` | XML de frmf2xml, `.pld` en `convertidos/` | hecho (`.rdf` sin Reports en la VM) |
| — | BD | Mac | `docs/guia-bd-cliente-local.md`, `legacy-extractor db-extraer` | `.dmp` del cliente | esquema en `lx-oracle`, `<ESQ>.lxbd.json` | hecho |
| 1 | Analizar | Mac | `legacy-extractor todo --entrada … --salida … --modulos …` | `convertidos/` (+ instantánea BD) | `modelo/`, `grafo/`, `docs/`, `migracion/`, `informes/` | hecho |
| 1b | Validar | Mac | `legacy-extractor validar-modelo <salida>` | `modelo/` | ok / errores | hecho |
| 1c | Informe | Mac | skill `informe-migracion` | `informes/<MÓD>/` | informe para el cliente | hecho |
| 2 | Clasificar | Mac | `legacy-extractor clasificar <salida> [--cliente]` | `modelo/` + `patrones/` | `clasificacion/` | hecho (12b) |
| 3 | Planificar | Mac | `legacy-extractor planificar <salida> --cliente clientes/<c>/config` | `modelo/` + `clasificacion/` | `plan/<FORM>.json` | hecho (12c, rama `paso-12c`) |
| 4R | Generar React | Mac | `legacy-extractor generar <salida> <MÓD> --destino react --destino-dir clientes/<c>/react` | `plan/` | `generado/`, `TAREAS_IA.json`, `manual/` | hecho (12c) |
| 4A | Generar APEX | Mac | `legacy-extractor generar <salida> <MÓD> --destino apex --destino-dir clientes/<c>/apex` | `plan/` | páginas listado + modal, menú, LOV, `generado/`, `TAREAS_IA.json`, `<MÓD>/sql/<mod>_<form>_manual_pkg.sql` | hecho (piloto formstoreact importado) |
| 5R | Completar React | Claude Code | skill `migrar-react <c> <MÓD> [<FORM>]` | `generado/TAREAS_IA.json` (+ modelo, BD) | `manual/<form>/reglas.ts`, `<MÓD>/TRAZABILIDAD_<FORM>.md`, vuelve a `generar` hasta 0 tareas | hecho |
| 5A | Completar APEX | Claude Code | skill `migrar-apex <c> <MÓD> [<FORM>]` | `generado/TAREAS_IA.json` (+ modelo, BD) | `<mod>_<form>_manual_pkg.sql`, páginas `<base>+50..99`, `<MÓD>/TRAZABILIDAD_<FORM>.md`, vuelve a `generar` hasta 0 tareas | hecho |
| 6 | Verificar | Mac | `legacy-extractor verificar <salida> <MÓD> --destino react\|apex --destino-dir clientes/<c>/<destino> [--build]`; sombra; navegador | manifiesto, trazabilidades, `manual/`, sombra | `<MÓD>/VERIFICACION.md` + `.json`, 0 sin diferencias | hecho (12d) |
| 7 | Levantar | Mac | `scripts/react.sh subir <c>` / `scripts/apex.sh subir <c>` (`bajar` para detener) | `clientes/<c>/react` o `apex` | app en local | hecho |
| 8 | Aprender | Mac | `legacy-extractor patrones proponer <salida> --destino-dir …`; revisión humana; `patrones promover <cid> --capa base\|acselx` | `TRAZABILIDAD_<FORM>.md` a mano + `clasificacion/` | `patrones/candidatos/` → `patrones/<capa>/aprendidos/` + `pruebas/<id>/` | hecho (12f) |

### Extracción a paquetes de BD (paso 12e, opcional)

Con `extraer_paquetes: true` en `clientes/<c>/config/generacion.yaml`, `planificar` saca a `plan/paquetes/LX_<FORM>.pks/.pkb`
los triggers y unidades que solo trabajan con datos (SQL estático, llamadas a la BD, ítems como parámetros;
`MESSAGE` + `RAISE FORM_TRIGGER_FAILURE` → `RAISE_APPLICATION_ERROR(-20000, …)`); cada elemento del plan dice
`paquete` o `paquete_descartado: <regla>`. `generar` copia el paquete a `<MÓD>/sql/` y pasa la firma a
`TAREAS_IA.json`; la skill solo conecta la llamada. `sombra/lx_paquetes.py <salida> <FORM>` lo compila en `lx-oracle`
y compara caso a caso con el código original (`plan/paquetes/RESULTADOS_PAQUETE_<FORM>.md`, salida = diferencias).
Viene desactivado: crear `LX_<FORM>` en el esquema de un cliente lo aprueba su DBA.

## Huecos conocidos

- **Las formas exactas casi no se repiten:** `proponer` da la forma tal cual; para que un patrón rinda, una persona
  amplía la firma antes de `promover`.
- **APEX cubre menos que React:** lookups POST-QUERY, LOV con binds o con varios retornos y criterios/parámetros de
  pantalla salen como tareas para la IA (`sin generador en destino apex`). Un módulo admite 25 pantallas generadas.

## Más detalle

- Comandos con tiempos reales (La Regional): `docs/guia-levantar-local.md` §3.
- Entornos: `docs/guia-apex-local.md`, `docs/guia-react-local.md`, `docs/VM_ORACLE_FORMS.md`.
- Diseño del pipeline híbrido: `docs/superpowers/specs/2026-12-09-pipeline-hibrido-design.md`.
