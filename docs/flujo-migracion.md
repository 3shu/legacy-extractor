# Flujo de migración: de Oracle Forms a APEX / React

Paso a paso de un cliente, desde los `.fmb` hasta la app revisada. Comandos desde la raíz de `legacy-extractor`
(Mac) con `C=clientes/<cliente>`, `S=$C/salida` y `<MÓD>` = módulo de `$C/config/modulos.yaml`.

```
convertir ─► analizar ─► [informe] ─► clasificar ─► planificar ─► generar ─► completar (IA) ─► verificar ─► revisión humana
   VM          Mac       Claude Code      Mac           Mac          Mac        Claude Code        Mac        Mac + VM
                                          ▲                                                                     │
                                          └──────── aprender (candidatos → catálogo, con aprobación humana) ◄───┘
```

| # | Paso | Dónde |
|---|---|---|
| 0 | Preparar fuentes | Mac |
| 1 | Convertir | **VM** (`ssh forms-vm-oracle`) |
| 2 | Traer lo convertido + instantánea de BD | Mac |
| 3 | Analizar | Mac |
| 3b | Informe de migración (opcional, recomendado) | Mac, Claude Code |
| 4 | Clasificar | Mac |
| 5 | Planificar | Mac |
| 6 | Crear la app destino (una vez por cliente) | Mac |
| 7 | Generar | Mac |
| 8 | Completar (IA) | Mac, Claude Code |
| 9 | Verificar | Mac |
| 10 | Levantar | Mac |
| 11 | Revisión humana | Mac (app nueva) + **VM** (Forms original) |
| 12 | Aprender | Mac |

## 0. Preparar fuentes (Mac)

Dejar en `$C/fuentes/` solo lo que se migra: `forms/*.fmb`, `librerias/*.pll` y `.olb` adjuntas, `menus/*.mmb`
(`reportes/*.rdf` si hay Reports). Copias, nunca los originales del cliente.
Definir los módulos en `$C/config/modulos.yaml` y los bloques especiales en `$C/config/generacion.yaml`.

## 1. Convertir (VM)

Binarios → texto: `.fmb/.mmb/.olb` → XML (frmf2xml), `.pll` → `.pld` (frmcmp_batch). Reanudable por sha256.

Se ejecuta como usuario **`oracle`** (dueño de Forms en la VM; `mario` no tiene permiso sobre las herramientas).
No usar `sudo`: borra `FORMS_INSTANCE` y deja `convertidos/` con dueño root.

```bash
# Mac: copiar el conversor y las fuentes
ssh forms-vm-oracle 'rm -rf /u01/lx/<cliente> && mkdir -p /u01/lx/<cliente>'
scp -r convert $C/fuentes forms-vm-oracle:/u01/lx/<cliente>/
# VM (como oracle)
ssh forms-vm-oracle
cd /u01/lx/<cliente>
export FORMS_INSTANCE=/u01/app/oracle/config/forms_builder_19
FORMS_PATH=$PWD/fuentes/librerias ./convert/convertir.sh --entrada fuentes --salida convertidos --dry-run
FORMS_PATH=$PWD/fuentes/librerias ./convert/convertir.sh --entrada fuentes --salida convertidos
```

Verificado el 2026-12-11 con FIANZAS de La Regional: 8 ok, 0 con problemas.

Revisar `convertidos/manifest_conversion.json` y `convertidos/logs/`. Los `.rdf` no se convierten en esta VM
(no tiene Reports). Detalle: [VM_ORACLE_FORMS.md](VM_ORACLE_FORMS.md).

## 2. Traer lo convertido + instantánea de BD (Mac)

```bash
scp -r forms-vm-oracle:/u01/lx/<cliente>/convertidos $C/
mkdir -p $C/convertidos/bd && cp $C/fuentes/bd/*.lxbd.json $C/convertidos/bd/
```

La instantánea `<ESQ>.lxbd.json` describe tablas, columnas y paquetes. Si no existe, se saca de la BD con
`.venv/bin/legacy-extractor db-extraer --salida $C/convertidos/bd --esquemas <ESQ>` (`LX_DB_*` en `.env`; importar
el volcado: [guia-bd-cliente-local.md](guia-bd-cliente-local.md)).

## 3. Analizar (Mac)

Modelo canónico JSON + grafo, documentación, propuesta de migración e informes. Determinista, con caché.

```bash
.venv/bin/legacy-extractor todo --entrada $C/convertidos --salida $S --modulos $C/config/modulos.yaml
.venv/bin/legacy-extractor validar-modelo $S
```

Sale: `$S/modelo/`, `grafo/`, `docs/`, `migracion/`, `informes/`.

### 3b. Informe de migración (Mac, Claude Code) — opcional, recomendado

Es el informe de alcance, riesgos y estimación de horas para el cliente. Conviene hacerlo antes de
seguir, porque sus preguntas abiertas (componentes que faltan en la entrada, librerías estándar,
roles) pueden cambiar el alcance y la estimación.

```
/informe-migracion $S <MÓDULO>     # → $C/informes/INFORME_<MÓDULO>.md
/informe-migracion $S CLIENTE      # → $C/informes/INFORME_CLIENTE.md (todos los módulos)
```

La skill solo lee `$S/informes/` y escribe fuera de `$S`, porque cada ejecución de `todo` borra y
reescribe esa carpeta. Las horas salen de `data/estimacion.yaml` (modo asistida, calibrado con un módulo;
la comparación con desarrollo tradicional va a `$S/migracion/estimacion_interna.json`, solo interna).

## 4. Clasificar (Mac)

Cada trigger y unidad del formulario se compara con el catálogo `patrones/` (base → acselx → cliente).

```bash
.venv/bin/legacy-extractor clasificar $S --cliente $C/config
```

Sale: `$S/clasificacion/` (`<FORM>.json`, `RESUMEN.md`).

## 5. Planificar (Mac)

Plan neutral por formulario: cada elemento queda `generado`, `pendiente_ia` o `pendiente_humano`.

```bash
.venv/bin/legacy-extractor planificar $S --cliente $C/config
```

Sale: `$S/plan/<FORM>.json` (y `plan/paquetes/` si `extraer_paquetes: true`; ver abajo).

## 6. Crear la app destino (Mac, una vez por cliente)

`generar` necesita que exista `$C/react/aplicacion/` o `$C/apex/aplicacion/`. La crea el paso 2 de la skill
(`migrar-react` / `migrar-apex`) a partir de `react/plantillas/aplicacion/` o `apex/plantillas/aplicacion/`.

## 7. Generar (Mac)

Código desde el plan (solo patrones verificados y metadatos del modelo); lo no reconocido va a `TAREAS_IA.json`.

```bash
.venv/bin/legacy-extractor generar $S <MÓD> --destino react --cliente $C/config --destino-dir $C/react
.venv/bin/legacy-extractor generar $S <MÓD> --destino apex  --cliente $C/config --destino-dir $C/apex
```

Reescribe siempre `generado/`; nunca toca lo manual (`manual/<form>/reglas.ts` en React;
`<mod>_<form>_manual_pkg.sql` y páginas `<base>+50..99` en APEX).

## 8. Completar con IA (Mac, Claude Code)

La skill resuelve solo las tareas de `TAREAS_IA.json`, escribe `TRAZABILIDAD_<FORM>.md` y vuelve a `generar` hasta
0 tareas.

```
/migrar-react <cliente> <MÓD> [<FORM>]
/migrar-apex  <cliente> <MÓD> [<FORM>]
```

## 9. Verificar (Mac)

Cobertura del plan, tareas cerradas, trazabilidad, archivos del manifiesto y sombra leída.

```bash
.venv/bin/legacy-extractor verificar $S <MÓD> --destino react --destino-dir $C/react [--build]
.venv/bin/legacy-extractor cobertura $S/modelo/formulario/<FORM>.json $C/react/<MÓD>/TRAZABILIDAD_<FORM>.md
```

Sale: `<MÓD>/VERIFICACION.md` y `.json`. Código de salida 0 = sin diferencias, 1 = diferencias, 2 = error.

## 10. Levantar (Mac)

Requiere la BD local `lx-oracle` (`colima start`; `docker compose --env-file .env -f docker/compose.yaml up -d`).

```bash
scripts/react.sh subir <cliente>    # o: scripts/apex.sh subir <cliente>
scripts/react.sh bajar              # al terminar
```

Detalle: [guia-react-local.md](guia-react-local.md), [guia-apex-local.md](guia-apex-local.md).

## 11. Revisión humana (Mac + VM)

- **Sombra** (Mac): `<MÓD>/sombra/sombra_<form>.py` ejecuta el mismo caso por PL/SQL (camino legado) y por la API;
  debe dar 0 diferencias. La escribe la skill del paso 8.
- **Navegador** (Mac): recorrer `<MÓD>/PRUEBAS.md` en la app nueva.
- **Forms original** (VM): abrir el mismo formulario en el runtime ([guia-forms-runtime.md](guia-forms-runtime.md))
  y comparar.

## 12. Aprender (Mac)

Lo resuelto a mano que se repite se convierte en patrón; la próxima vez lo genera `generar`, sin IA.

```bash
.venv/bin/legacy-extractor patrones proponer $S --destino-dir $C/react     # → patrones/candidatos/<cid>/
# revisión humana del candidato (ampliar la firma si hace falta)
.venv/bin/legacy-extractor patrones promover <cid> --capa base|acselx      # → patrones/<capa>/aprendidos/
```

Luego se repite desde el paso 4.

## Extracción a paquetes de BD (opcional)

Con `extraer_paquetes: true` en `generacion.yaml`, `planificar` saca a `plan/paquetes/LX_<FORM>.pks/.pkb` la lógica
que solo trabaja con datos; `generar` la copia a `<MÓD>/sql/` y `scripts/apex.sh` la compila.
`.venv/bin/python sombra/lx_paquetes.py $S <FORM>` comprueba la equivalencia en `lx-oracle`. Viene desactivado:
crear `LX_<FORM>` en el esquema del cliente lo aprueba su DBA.

## Huecos conocidos

- `.rdf` (Reports): sin conversión en la VM actual.
- APEX cubre menos que React: lookups POST-QUERY, LOV con binds o varios retornos y parámetros de pantalla salen
  como tareas para la IA.
- Las formas exactas casi no se repiten: para que un patrón rinda, una persona amplía la firma antes de `promover`.
