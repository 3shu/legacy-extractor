# Diseño — Migración de Oracle Forms a APEX con skills de IA

Fecha: 2026-12-05. Estado: borrador para aprobación.

## 1. Intención y por qué

legacy-extractor hoy analiza un sistema Oracle Forms/Reports y produce modelo canónico, documentación, riesgos,
complejidad, módulos e informes con estimación. No migra código (`context.md` §1).

El usuario quiere el paso siguiente: **migrar** los formularios analizados al destino que elija cada cliente.
Habrá dos destinos: **Oracle APEX** (este diseño) y, más adelante, **React + NestJS**. El trabajo de
refactorización lo hace una **skill de IA** (Claude Code) que parte de lo que el extractor ya produjo. El extractor
sigue siendo la herramienta determinista de análisis y estimación; la skill es el motor de migración.

## 2. Decisiones del usuario (2026-12-05)

- La migración la hacen skills de IA, una por destino; el cliente decide el destino.
- Cambia el alcance de `context.md` §1: el proyecto ya migra (mediante skills).
- La confidencialidad del código del cliente **no aplica** a la migración: las skills leen código y XML.
- Se instala lo necesario para probar en local.
- Destino APEX: **última versión estable (26.2, nov. 2026) en la misma BD** donde viven las tablas y paquetes
  del sistema Forms.
- Enfoque **A**: la skill escribe la aplicación en **APEXlang** y la valida/importa con SQLcl.
- Carpetas `apex/` y `react/` en la raíz del proyecto.
- **La herramienta es interna** del equipo de migración: el cliente nunca recibe ni ve este proyecto. El cliente
  se queda solo con el resultado (la aplicación APEX con sus paquetes, o el código React + NestJS).
- **Con un cliente real, la migración se hace desde este proyecto.** En los servidores del cliente solo corre la
  fase convertir (`convert/convertir.py`: `.fmb` → XML, `.pll` → `.pld`, `.rdf` → XML). Bajo NDA se traen al
  proyecto (`clientes/<cliente>/`) los XML convertidos y los objetos Oracle necesarios, y ahí se analiza, se estima
  y se migra. Además se pide acceso a su BD (de desarrollo) para validar paquetes, funciones, etc.
- **Autenticación: cuentas de BD** (lo más fiel a Forms). Se entrega además una **recomendación de mejora** de
  autenticación/autorización, tanto para APEX como para React.

### Decisiones de diseño (de quien escribió el documento; corregibles)
- Confidencialidad levantada para todos los clientes (bajo NDA), salvo que un cliente exija otra cosa. La regla
  "sin nube / sin IA" de `context.md` §2 queda solo para el extractor.
- Piloto: workspace APEX con esquema de análisis APP_DATA y paquetes en APP_DATA (dueño de las tablas). Con varios
  esquemas en un cliente, se decide por cliente y se anota en `convenciones.md`.
- Si `gvenzl/oracle-free:23-slim` no admite APEX, **se detiene y se pregunta** antes de recrear `lx-oracle`
  (borraría APP_DATA, del que dependen el Forms de la VM y `test_bd_viva_coincide_con_fixtures`).
- APEXlang se verifica primero (§13 paso 2: `apex export -exptype apexlang`, `apex validate`, `apex import`,
  importación de la aplicación completa). Si falla en general, el paso se detiene y se decide con el usuario; no
  hay paso automático al enfoque B.
- Una aplicación APEX por cliente (§6).

## 3. Objetivos, no-objetivos, anti-objetivos

**Objetivos**
- Una skill `migrar-apex` que, para un módulo (o un formulario) de un cliente, produzca: paquetes PL/SQL con la
  lógica, la aplicación (o sus páginas) en APEXlang, y una matriz de trazabilidad Forms → APEX.
- Una guía paso a paso (`apex/GUIA_MIGRACION_APEX.md`) y una tabla de equivalencias Forms → APEX que la skill y
  las personas usan por igual.
- Un entorno local (APEX 26.2 + ORDS + SQLcl sobre `lx-oracle`) donde lo generado se compila, valida, importa y
  se abre en el navegador.
- Piloto con formstoreact (6 formularios, cafetería) comparado contra el Forms que ya corre en la VM.

**No-objetivos**
- React + NestJS (solo se crea `react/` con un README que dice que está reservado).
- Migrar Reports (`.rdf`): fuera de este diseño; se anota como pendiente.
- Volver no determinista al extractor: `analizar`, `todo`, informes, etc. no cambian ni usan IA.
- Compatibilidad con APEX < 26.1 (APEXlang no existe ahí).

**Anti-objetivos (sería un fracaso aunque "funcione")**
- Que algo del formulario se pierda en silencio: todo trigger, unidad de programa, ítem, LOV, relación y alerta
  debe aparecer en la trazabilidad con destino o con "no migrado + razón" (misma regla que `no_extraido`).
- Afirmar que una página funciona sin haberla importado y abierto.
- Inventar tablas, columnas o reglas que no están en el modelo o en la BD.

## 4. Enfoques considerados

| Enfoque | Qué es | A favor | En contra |
|---|---|---|---|
| **A. APEXlang (elegido)** | La skill escribe `.apx` + SQL; `apex validate` / `apex import` de SQLcl | Texto legible y comparable, ciclo escribir→validar→corregir→importar, git | Formato nuevo (26.1); la skill necesita ejemplos reales; solo APEX ≥ 26.1 |
| B. Exportación SQL clásica | La skill escribe `f<id>.sql` con `wwv_flow_imp` | Sirve en APEX viejos | Miles de llamadas a API interna con ids; Oracle desaconseja editarla; frágil |
| C. Paquetes + guía manual | La skill genera PL/SQL y una persona arma páginas en App Builder | Fácil de entender | Lento, no repetible, no aprovecha la IA en la UI |

C queda como **salida de escape** por página: si una pantalla no se logra en APEXlang tras los intentos, la
skill deja paquetes + instrucciones para armarla a mano y lo marca en la trazabilidad.

El asistente de "proyecto de migración" de APEX que leía el XML de frmf2xml no se usa: quedó sin soporte en
APEX 21.1.

## 5. Estructura de carpetas

```
legacy-extractor/
  apex/                              motor de migración a APEX (en git)
    README.md                        qué es, requisitos, cómo invocar la skill
    GUIA_MIGRACION_APEX.md           paso a paso (personas y skill)
    referencia/
      equivalencias.md               tabla Forms → APEX (ver §7)
      apexlang/                      ejemplos reales exportados de nuestro APEX 26.2 (§8)
      convenciones.md                nombres de paquetes, páginas, ítems, ids de aplicación, esquemas
      seguridad.md                   cuentas de BD hoy + base de la recomendación de mejora
    plantillas/
      TRAZABILIDAD.md                plantilla de la matriz
      PRUEBAS.md                     plantilla del checklist de equivalencia
  react/README.md                    reservado para React + NestJS
  .claude/skills/migrar-apex/SKILL.md   la skill (Claude Code solo descubre skills aquí); remite a apex/
  docker/                            se agregan ORDS y la instalación de APEX (§9)

clientes/<cliente>/apex/             salida por cliente (fuera de git)
  aplicacion/                        fuente APEXlang de la única aplicación del cliente (§6)
  <MÓDULO>/
    sql/                             paquetes PL/SQL (<MOD>_<FORM>_PKG), vistas, DDL auxiliar
    TRAZABILIDAD.md                  matriz Forms → APEX del módulo
    PRUEBAS.md                       checklist de equivalencia y resultado
    PENDIENTES.md                    lo no migrado, con razón
  MEJORAS_SEGURIDAD.md               recomendación de autenticación/autorización (APEX y React)
```

## 6. Unidad de trabajo y aplicación APEX

- **Una aplicación APEX por cliente**, con las páginas agrupadas por módulo (prefijo de alias y rango de
  números de página por módulo, definido en `convenciones.md`). Motivo: el sistema Forms es uno solo y los menús
  navegan entre módulos; varias aplicaciones obligarían a compartir sesión entre apps. *(Decisión de diseño,
  corregible.)*
- APEXlang no importa páginas sueltas: se importa siempre la aplicación completa. Por eso la fuente APEXlang
  vive en `clientes/<cliente>/apex/aplicacion/` (una sola) y cada módulo solo agrega sus páginas y componentes;
  `sql/` y la trazabilidad sí van por módulo.
- La skill trabaja **por formulario dentro de un módulo**, en el orden que sugiere el informe (dependencias del
  grafo primero: librerías y objetos compartidos, luego formularios hoja, luego los que navegan a otros).

## 7. Equivalencias Forms → APEX (borrador de `equivalencias.md`)

| Forms | APEX / BD | Notas |
|---|---|---|
| Bloque de datos sobre tabla | Región Formulario (un registro) o Interactive Grid (multirregistro) | `registros_mostrados` > 1 → IG |
| Bloque maestro-detalle (relación) | Página con formulario + IG detalle, o IG maestro + IG detalle | Relación del modelo → enlace de columnas |
| Bloque de control (sin tabla) | Ítems de página sin origen | |
| Ítem de texto / lista / casilla / radio | Text Field / Select List / Checkbox / Radio Group | Del tipo e `elementos_lista` |
| Ítem obligatorio, máscara, longitud | Value Required, Format Mask, Maximum Length | |
| Valor inicial | Default del ítem | `:GLOBAL`, `$$DATE$$` → expresión equivalente |
| LOV + grupo de registros | LOV compartida (SQL) | Con mapeo de columnas de retorno |
| `WHEN-VALIDATE-ITEM` / `-RECORD` | Validación (PL/SQL que llama al paquete) | Lógica en `<MOD>_<FORM>_PKG` |
| `PRE-INSERT/UPDATE/DELETE`, `ON-*` | Proceso de página o trigger de BD | Preferir paquete; trigger de BD solo si ya era regla de datos |
| `POST-QUERY` (campos calculados) | Columna calculada en la consulta o vista | |
| `WHEN-BUTTON-PRESSED` | Botón + proceso o Dynamic Action | Según si va al servidor |
| `WHEN-NEW-*-INSTANCE`, `KEY-*` | Dynamic Action, o se descarta | Navegación de Forms sin equivalente → PENDIENTES con razón |
| Alertas / `MESSAGE` | `apex_error`, mensajes de éxito, confirmaciones | |
| `CALL_FORM` / `OPEN_FORM` / `NEW_FORM` | Enlace/redirección a página (modal si era `CALL_FORM`) | Parámetros → ítems de página |
| Unidades de programa / `.pll` | Paquetes PL/SQL en BD | Built-ins de Forms se reemplazan o se marcan |
| Menú (`.mmb`) | Navigation Menu + esquemas de autorización | Roles de menú → autorización |
| `:GLOBAL.*`, `:PARAMETER.*` | Application Items / ítems de página | |
| Usuarios y roles de BD (`DEFAULT USER`, roles de menú) | Autenticación "Database Accounts" + esquemas de autorización que consultan los roles de BD del usuario | Decisión del usuario |
| `USER` en PL/SQL | `:APP_USER` / `SYS_CONTEXT('APEX$SESSION','APP_USER')` | En APEX `USER` devuelve el esquema de análisis: riesgo `sesion_bd`, revisar uno a uno |

La tabla final se escribe y prueba durante el piloto; lo que no tenga equivalente confirmado se marca `SUPUESTO:`.

## 8. Cómo aprende APEXlang la skill

El formato es de 2026 y el modelo lo conoce poco. Antes de migrar nada:
1. Crear en el APEX local, con el App Builder, una aplicación de referencia que cubra los patrones de §7
   (formulario, IG, maestro-detalle, LOV, validación, proceso, dynamic action, modal, menú, autorización).
2. Exportarla con `apex export -exptype apexlang` y guardarla en `apex/referencia/apexlang/`.
3. La skill copia patrones de esos ejemplos en lugar de escribir APEXlang de memoria.

## 9. Entorno local (instalación)

Todo requiere aprobación explícita antes de descargar (regla del proyecto):

| Pieza | Versión | De dónde | Dónde corre |
|---|---|---|---|
| APEX | 26.2 | `apex-latest.zip` de oracle.com | instalado en `lx-oracle` (FREEPDB1) |
| ORDS | ≥ 26.1.1 | imagen oficial de container-registry.oracle.com o zip | contenedor nuevo en `docker/compose.yaml` |
| SQLcl | ≥ 26.1 | zip de oracle.com | Mac (Java 27 ya instalado) |

Riesgos a verificar al instalar:
- `lx-oracle` usa la imagen `gvenzl/oracle-free:23-slim`, que quita componentes; hay que comprobar que APEX
  se instala completo. Plan B: imagen completa (`gvenzl/oracle-free:23`, la de `lx-formsrepo`).
- El reenvío de puertos de Colima está caído en esta Mac (`context.md` §5): ORDS en la misma red de docker
  evita el problema para la BD; el navegador llega a ORDS por el túnel.

### Cliente real
- **En el servidor del cliente:** solo `convertir.py` (y, si se usa, `db-extraer`, que es solo SELECT).
- **Se trae al proyecto** (`clientes/<cliente>/`, fuera de git): los XML/`.pld` convertidos, la instantánea
  `.lxbd.json` y el **DDL + código** de los objetos de BD que usan los formularios (tablas, vistas, secuencias,
  paquetes, funciones, triggers), más datos de prueba si el cliente los da. Propuesta: el cliente lo entrega con
  herramientas de Oracle (Data Pump `expdp` de estructura + datos de prueba, o `DBMS_METADATA`/`ddl` de SQLcl);
  no se agrega código al extractor para esto salvo que haga falta.
- **Se migra aquí:** ese esquema se carga en `lx-oracle` (con APEX local) y la skill compila, importa y prueba en
  local. La comparación de comportamiento se hace contra el Forms del cliente o, si se puede, levantando sus
  `.fmb` en el runtime de Forms de la VM contra la copia local.
- **Validación en la BD del cliente** (con el acceso que otorgue): compilar ahí los paquetes y funciones nuevos o
  modificados para confirmar que funcionan con sus objetos reales. Instalar la aplicación final en su entorno es
  la entrega, no parte del trabajo diario.
- Conexiones de SQLcl con variables de entorno (`.env`, como `LX_DB_*`); nunca credenciales en archivos de git.

## 10. Flujo de la skill (por formulario)

1. **Contexto**: leer `informes/<MÓDULO>/datos_informe.json`, el manifiesto `migracion/manifiesto_<MOD>.json`,
   `modelo/formulario/<FORM>.json` y, si hace falta detalle, el XML de frmf2xml; consultar la BD para
   columnas/constraints reales.
2. **Plan del formulario**: aplicar `equivalencias.md` a cada elemento; escribir la trazabilidad (todo elemento
   con destino o "no migrado + razón") antes de generar.
3. **PL/SQL**: generar `<MOD>_<FORM>_PKG` (y vistas si hacen falta) → compilar con SQLcl → corregir hasta
   compilar sin errores.
4. **APEXlang**: agregar páginas/componentes a la aplicación → `apex validate` → `apex import` → corregir.
5. **Prueba**: abrir la página (navegador vía ORDS), recorrer `PRUEBAS.md` contra el mismo formulario en el Forms
   de la VM; el usuario confirma lo que la skill no puede ver.
6. **Cierre**: actualizar trazabilidad, `PENDIENTES.md`; nada se da por migrado sin el paso 5.

Límite de intentos por página (p. ej. 3 ciclos de validación fallidos) → salida de escape C.

## 11. Cambios en el proyecto

- `context.md`: §1 (ya migra, mediante skills; el extractor sigue sin IA), §2 (la regla "sin IA" aplica al
  extractor; las skills de migración sí usan IA; confidencialidad revertida), §4 (carpetas `apex/`, `react/`),
  §8 (paso 11 — Migración a APEX) y §9.
- `.claude/settings.json`: quitar las reglas deny sobre `clientes/**` que impiden a la skill leer fuentes,
  convertidos y modelo.
- `CLAUDE.md`: mencionar `apex/`, `react/` y la skill.
- Sin cambios en el código del extractor, salvo que el piloto demuestre que falta algo en el modelo (sería otro
  cambio con su propio paso).

## 11a. Qué se reutiliza de formstoreact (solo lectura; se copia, no se modifica)

`../formstoreact` migró el módulo ORDERS de la misma cafetería a React + NestJS, validado (31/31 en modo sombra).

| De formstoreact | Uso en APEX |
|---|---|
| Principios: la BD es la fuente de verdad (los paquetes se invocan, no se reescriben); fase 1 = replicar, no mejorar; cada regla con comentario `Origen:` | Reglas de la skill y de la guía |
| `docs/REGLAS_DE_NEGOCIO.md`: los 22 triggers de ORDERS clasificados en PL/SQL / reimplementado / interfaz | Modelo de `TRAZABILIDAD.md`; para ORDERS, la clasificación es la respuesta esperada del piloto (cambia "API" por proceso/validación APEX) |
| Escenarios de `stage4_validate` y `stage5_shadow` (precios, totales, guardas ORA-20001..20004, ciclo de vida, pago, secuencias, bloqueo de borrado con su mensaje exacto) | Casos de `PRUEBAS.md` del piloto. El camino "moderno" deja de ser la API: se opera la página APEX (navegador) y se compara el estado de la BD con el del camino PL/SQL directo |
| `legacy/sql`, `docker/init` (APP_DATA) | Ya cargados en `lx-oracle`; nada que hacer |
| `docs/GUION_DEMO.md` | Base de un guion de demo APEX; ORDERS queda con dos destinos lado a lado |
| `api/` + `web/` | No aplica a APEX; será el ejemplo de referencia del motor `react/` |
| `pipeline/stage1_parse` | No: lo reemplaza legacy-extractor |

Por eso el piloto usa **ORDERS** como formulario central (§13).

## 11b. Entregables al cliente

Por módulo, en `clientes/<cliente>/apex/`: la aplicación (APEXlang y su export SQL para instalar), los paquetes
y el DDL, `TRAZABILIDAD.md`, `PRUEBAS.md`, `PENDIENTES.md` y `MEJORAS_SEGURIDAD.md` (recomendación de mejora de
autenticación/autorización). Nada de este proyecto (extractor, skills, guías internas) se entrega.

## 12. Qué queda para quien construya

- El texto exacto de la skill, la guía y `convenciones.md`.
- El rango de números de página por módulo y el id de aplicación.
- Cómo se automatiza la prueba en el navegador (Claude in Chrome o manual).
- Cómo verificar la equivalencia de datos (mismas filas insertadas/actualizadas que en Forms).

## 13. Orden de trabajo propuesto

1. Instalar APEX 26.2 + ORDS + SQLcl en local (con aprobación de cada descarga).
2. Aplicación de referencia y ejemplos APEXlang (§8).
3. `apex/` (guía, equivalencias, convenciones, plantillas), `react/README.md`, la skill, cambios de §11.
4. Piloto formstoreact: un formulario simple (p. ej. CATEGORIAS) para probar el ciclo, luego ORDERS (maestro-detalle,
   con los escenarios de formstoreact como prueba de equivalencia), luego el menú.
5. Ajustar equivalencias y guía con lo aprendido; cerrar el paso.
