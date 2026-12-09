# Motor de migración a Oracle APEX

Lleva un sistema Oracle Forms analizado por legacy-extractor a una aplicación **Oracle APEX 26.2** en la misma BD,
escrita en **APEXlang** y validada/importada con SQLcl. El trabajo lo hace la skill de Claude Code `migrar-apex`
(`.claude/skills/migrar-apex/SKILL.md`); una persona puede seguir los mismos pasos con la guía.

| Archivo | Para qué |
|---|---|
| `GUIA_MIGRACION_APEX.md` | Paso a paso: preparar al cliente, analizar, migrar por formulario, probar, validar, entregar |
| `referencia/equivalencias.md` | Forms → APEX, con el ejemplo APEXlang real de cada patrón |
| `referencia/convenciones.md` | Ids, rangos de páginas, alias, nombres de paquetes e ítems |
| `referencia/seguridad.md` | Cuentas y roles de BD hoy; base de la recomendación de mejora |
| `referencia/apexlang/` + `referencia/LEEME.md` | App de referencia 900 exportada de nuestro APEX |
| `plantillas/aplicacion/` | Esqueleto APEXlang de la app del cliente (login, inicio, menú, tema); se copia e importa, sin App Builder |
| `plantillas/` | `TRAZABILIDAD.md`, `PRUEBAS.md`, `PENDIENTES.md`, `MEJORAS_SEGURIDAD.md` |

Requisitos: entorno de `docs/guia-apex-local.md` (APEX 26.2, ORDS, SQLcl 26.3) y la salida de
`legacy-extractor todo` del cliente. Invocar: `/migrar-apex <cliente> <MÓDULO> [<FORM>]`.
