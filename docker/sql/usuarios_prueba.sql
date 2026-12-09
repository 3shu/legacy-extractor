-- Usuarios de prueba del motor React (paso 12) en FREEPDB1: como usuarios de Forms de APP_DATA.
--   LX_VENDEDOR  con el rol LX_VENTAS
--   LX_CONSULTA  sin el rol
-- Ambos: CREATE SESSION, DML sobre las tablas, SELECT sobre secuencias, EXECUTE sobre el código y un
-- sinónimo privado por objeto (la API escribe ORDERS, pkg_orders sin calificar, como Forms).
-- Recorre DBA_OBJECTS de APP_DATA: sirve aunque cambien los objetos. Idempotente.
-- Contraseñas por variables de sustitución (&vendedor, &consulta), nunca en este archivo:
-- las define docker/usuarios_prueba.sh (o docker/initdb/01_lx.sh) por stdin.
SET VERIFY OFF FEEDBACK OFF
WHENEVER SQLERROR EXIT FAILURE
ALTER SESSION SET CONTAINER = FREEPDB1;

DECLARE
  n PLS_INTEGER;

  PROCEDURE ejecutar(p_sql VARCHAR2) IS
  BEGIN
    EXECUTE IMMEDIATE p_sql;
  END;

  PROCEDURE usuario(p_nombre VARCHAR2, p_clave VARCHAR2) IS
  BEGIN
    SELECT COUNT(*) INTO n FROM dba_users WHERE username = p_nombre;
    IF n = 0 THEN
      ejecutar('CREATE USER ' || p_nombre || ' IDENTIFIED BY "' || p_clave || '"');
    ELSE  -- la contraseña sigue a .env
      ejecutar('ALTER USER ' || p_nombre || ' IDENTIFIED BY "' || p_clave || '" ACCOUNT UNLOCK');
    END IF;
    ejecutar('GRANT CREATE SESSION TO ' || p_nombre);
    FOR o IN (SELECT object_name, object_type FROM dba_objects
               WHERE owner = 'APP_DATA'
                 AND object_type IN ('TABLE', 'VIEW', 'SEQUENCE', 'PACKAGE', 'FUNCTION', 'PROCEDURE')
                 AND object_name NOT LIKE 'BIN$%'
               ORDER BY object_name) LOOP
      ejecutar('GRANT ' || CASE o.object_type
                              WHEN 'TABLE' THEN 'SELECT, INSERT, UPDATE, DELETE'
                              WHEN 'VIEW' THEN 'SELECT'
                              WHEN 'SEQUENCE' THEN 'SELECT'
                              ELSE 'EXECUTE' END
               || ' ON APP_DATA."' || o.object_name || '" TO ' || p_nombre);
      ejecutar('CREATE OR REPLACE SYNONYM ' || p_nombre || '."' || o.object_name
               || '" FOR APP_DATA."' || o.object_name || '"');
    END LOOP;
  END;
BEGIN
  SELECT COUNT(*) INTO n FROM dba_roles WHERE role = 'LX_VENTAS';
  IF n = 0 THEN
    ejecutar('CREATE ROLE LX_VENTAS');
  END IF;
  usuario('LX_VENDEDOR', '&vendedor');
  usuario('LX_CONSULTA', '&consulta');
  ejecutar('GRANT LX_VENTAS TO LX_VENDEDOR');
END;
/
