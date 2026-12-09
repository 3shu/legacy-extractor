# Recomendación de mejora de seguridad — <CLIENTE>

Fase 1 replica el modelo de Forms: cada persona entra con su usuario de BD, la API abre las conexiones con esas
credenciales (guardadas solo en la memoria del servidor) y los roles de BD deciden qué puede hacer. Esta es la
recomendación para una fase posterior; no está aplicada.

## Situación actual (encontrada en el análisis)

- Autenticación: …
- Roles y quién los usa: …
- Usos de `USER` / privilegios de sesión revisados: …

## Recomendación

| # | Cambio | Por qué | Esfuerzo |
|---|---|---|---|
| 1 | Autenticación centralizada (SSO/OIDC de la empresa) en lugar de cuentas de BD | La API deja de manejar contraseñas de BD; desaparecen las cuentas personales con privilegios directos | … |
| 2 | Roles de aplicación (en el IdP o en una tabla propia) en lugar de roles de BD | Autorización revisable sin DBA | … |
| 3 | La API con un usuario de BD técnico de privilegios mínimos (solo los paquetes y vistas que usa) | Menos superficie; pool de conexiones normal | … |
| 4 | Auditoría con el usuario de la persona en un contexto (`DBMS_SESSION.SET_IDENTIFIER` o `CLIENT_IDENTIFIER`) | Con usuario técnico, `USER` ya no identifica a la persona | … |
| 5 | HTTPS y cookie `Secure` fuera de local; sesiones en un almacén compartido si hay varias instancias | Hoy la cookie viaja en claro en `http://localhost` y las sesiones viven en un proceso | … |
