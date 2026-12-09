# Seguridad en la migración a React + NestJS

## Hoy (fase 1: replicar)

- **Cuentas de BD, como Forms.** `POST /api/auth/login {usuario, contrasena}` abre una conexión con esas
  credenciales; si Oracle la acepta se crea una sesión con un id opaco aleatorio (32 bytes) en una cookie
  `lx_sesion` `HttpOnly; SameSite=Strict; Path=/`. ORA-01017 → 401 "Usuario o contraseña incorrectos",
  ORA-28000 → 401 "Cuenta bloqueada", ORA-28001 → 401 "Contraseña caducada" (`api/src/auth/auth.controller.ts`).
- **Las credenciales viven solo en la memoria del servidor** (`api/src/auth/sesiones.service.ts`), con caducidad
  por inactividad (`LX_REACT_SESION_MINUTOS`, 30 por defecto). Nunca en el navegador ni en disco. Si la API se
  reinicia, todos vuelven a `/login` (la web convierte cualquier 401 en `SesionExpirada` y redirige).
- **Todo corre como el usuario de BD** (`api/src/oracle.service.ts`): `USER`, `SESSION_ROLES` y privilegios se
  comportan como en Forms; los objetos del dueño se alcanzan por sinónimos y grants. node-oracledb thin no admite
  pool heterogéneo (NJS-089): una conexión por llamada.
- **Roles:** se leen de `SESSION_ROLES` al iniciar sesión; `@Roles('<ROL>')` en un controller → 403 sin el rol
  (`api/src/auth/sesion.guard.ts`). El menú oculta lo no autorizado. Todo lo demás exige sesión (guard global);
  `@Publica()` solo en login, logout y salud.
- **CORS** solo para `http://localhost:${LX_REACT_WEB_PORT}` con `credentials: true`.
- `USER`, roles de sesión y privilegios del usuario en el código Forms (riesgo `sesion_bd` del extractor) se revisan
  uno a uno, pero aquí funcionan igual que en Forms: no hace falta cambiarlos (a diferencia de APEX).
- Usuarios de prueba locales: `docker/usuarios_prueba.sh` crea `LX_VENDEDOR` (rol `LX_VENTAS`) y `LX_CONSULTA`
  (sin el rol) con sinónimos y grants, para probar la plantilla y la referencia.

## Base de la recomendación de mejora (`MEJORAS_SEGURIDAD.md` del cliente)

La de `react/plantillas/MEJORAS_SEGURIDAD.md`: IdP (SSO/OIDC) en lugar de cuentas de BD, roles de aplicación,
la API con un usuario técnico de mínimo privilegio y pool normal, auditoría con el usuario de la persona en un
contexto de sesión, HTTPS + cookie `Secure` y almacén de sesiones compartido si hay varias instancias.
