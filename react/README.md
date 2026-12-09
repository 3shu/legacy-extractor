# Motor de migración a React + NestJS

Lleva un sistema Oracle Forms analizado por legacy-extractor a una aplicación **NestJS 12 + node-oracledb (thin)**
y **React 19 + Vite + TanStack + shadcn/ui** sobre la misma BD, con autenticación por cuentas de BD y **modo sombra**
(los mismos escenarios por la BD y por la API, comparados). El trabajo lo hace la skill de Claude Code
`migrar-react` (`.claude/skills/migrar-react/SKILL.md`); una persona puede seguir los mismos pasos con la guía.
Pila fija para todos los clientes.

| Archivo | Para qué |
|---|---|
| `GUIA_MIGRACION_REACT.md` | Paso a paso: preparar al cliente, analizar, migrar por formulario, sombra, probar, entregar |
| `referencia/equivalencias.md` | Forms → React/NestJS, con el ejemplo real de cada patrón |
| `referencia/convenciones.md` | Rutas, nombres, variables, paquetes |
| `referencia/seguridad.md` | Cuentas y roles de BD hoy; base de la recomendación de mejora |
| `referencia/api/`, `referencia/web/` + `referencia/LEEME.md` | ORDERS de la cafetería (de formstoreact) con login; índice de patrones |
| `referencia/sombra/sombra_orders.py` + `referencia/TRAZABILIDAD_ORDERS.md` | Sombra (31/31) y trazabilidad de ORDERS |
| `plantillas/aplicacion/` | Esqueleto de la app del cliente (login, inicio, menú vacío, filtro ORA, Swagger) |
| `plantillas/` | `sombra_PLANTILLA.py`, `TRAZABILIDAD.md`, `PRUEBAS.md`, `PENDIENTES.md`, `MEJORAS_SEGURIDAD.md`, `PATRONES_NUEVOS.md` |
| `../sombra/lx_sombra.py` | Biblioteca del modo sombra, compartida con APEX |
| `ATRIBUCION.md`, `LICENSE-MIT-0` | Origen del material (aws-samples MIT-0, shadcn-admin MIT) |

Requisitos: Node 24 / npm 11, `lx-oracle` con el esquema del cliente, la salida de `legacy-extractor todo` y
`.venv` (python-oracledb para la sombra). Dependencias npm: `npm ci` (versiones de los `package-lock.json`).
Levantar una app localmente: `docs/guia-react-local.md`.
Invocar: `/migrar-react <cliente> <MÓDULO> [<FORM>]`.
