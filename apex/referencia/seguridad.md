# Seguridad en la migración a APEX

## Hoy (fase 1: replicar)

- **Autenticación "Database Accounts":** el usuario entra con su usuario y contraseña de la BD, como en Forms.
  `:APP_USER` es el usuario de BD. Verificado con la app de referencia (`APP_DATA`).
- **Las sesiones de BD no son del usuario:** APEX ejecuta todo con el esquema de análisis. `USER` en PL/SQL
  devuelve ese esquema, no el usuario conectado. Todo uso de `USER`, `SESSION_ROLES` o privilegios del usuario en
  el código Forms se revisa uno a uno (riesgo `sesion_bd` del extractor) y se cambia a `:APP_USER`.
- **Roles de menú / roles de BD → autorizaciones** que consultan `DBA_ROLE_PRIVS` con `:APP_USER`
  (`apex/referencia/apexlang/lx-referencia/shared-components/authorizations.apx`). Requisito en la BD:
  `GRANT SELECT ON SYS.DBA_ROLE_PRIVS TO <esquema de análisis>`. Si el cliente no lo concede: vista propia sobre
  sus tablas de seguridad o `SUPUESTO:` y pregunta abierta en `PENDIENTES.md`.
  SUPUESTO: roles concedidos de forma indirecta (rol dentro de rol) no se ven con esta consulta; usar
  `CONNECT BY` sobre `DBA_ROLE_PRIVS` si el cliente anida roles.
- **Ítems con parámetros en la URL:** `sessionStateProtection: checksumRequiredSessionLevel` en los ítems
  ocultos que reciben claves (como hace el asistente de APEX).

## Base de la recomendación de mejora (`MEJORAS_SEGURIDAD.md` del cliente)

Se entrega como recomendación, no se aplica en fase 1:

1. Autenticación centralizada (SSO/OIDC de la empresa) en lugar de cuentas de BD; desaparecen las cuentas de BD
   personales con privilegios directos.
2. Autorización por roles de aplicación (APEX ACL o tabla de roles propia) en lugar de roles de BD.
3. Un esquema de análisis con privilegios mínimos (solo los paquetes y vistas que usa la app) distinto del dueño
   de las tablas.
4. Auditoría: `:APP_USER` en columnas de auditoría o en un contexto (`DBMS_SESSION.SET_IDENTIFIER`), porque el
   usuario de BD ya no identifica a la persona.
5. Para React + NestJS (destino futuro): la misma separación —IdP para autenticar, roles de aplicación, la API
   con un usuario de BD técnico de privilegios mínimos.
