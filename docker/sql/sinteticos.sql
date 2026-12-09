-- SINTÉTICO: esquema LX_SINT para las pruebas del paso 6 (escrito a mano).
-- Cubre lo que no traen las semillas de AWS: auditoría con USER/SYS_CONTEXT, paquete con
-- estado, bloqueo explícito, SQL dinámico, código envuelto, objeto inválido, vista,
-- secuencia, sinónimo, tipo con cuerpo, restricciones de todos los tipos.
WHENEVER SQLERROR CONTINUE
SET DEFINE OFF
ALTER SESSION SET CONTAINER = FREEPDB1;

CREATE USER lx_sint NO AUTHENTICATION QUOTA UNLIMITED ON users;
GRANT EXECUTE ON sys.dbms_lock TO lx_sint;
ALTER SESSION SET CURRENT_SCHEMA = lx_sint;

CREATE TABLE clientes (
  cliente_id NUMBER(10) CONSTRAINT pk_clientes PRIMARY KEY,
  nombre     VARCHAR2(100 CHAR) NOT NULL,
  documento  VARCHAR2(20) CONSTRAINT uk_clientes_documento UNIQUE
);

CREATE TABLE polizas (
  poliza_id  NUMBER(10) CONSTRAINT pk_polizas PRIMARY KEY,
  numero     VARCHAR2(20) NOT NULL,
  cliente_id NUMBER(10) NOT NULL
             CONSTRAINT fk_polizas_cliente REFERENCES clientes (cliente_id) ON DELETE CASCADE,
  estado     VARCHAR2(10) DEFAULT 'VIGENTE'
             CONSTRAINT ck_polizas_estado CHECK (estado IN ('VIGENTE', 'ANULADA')),
  prima      NUMBER(12,2),
  creado_por VARCHAR2(128) DEFAULT USER,
  creado_en  DATE DEFAULT SYSDATE
);

CREATE TABLE auditoria (
  tabla     VARCHAR2(30),
  operacion VARCHAR2(1),
  clave     VARCHAR2(40),
  usuario   VARCHAR2(128),
  terminal  VARCHAR2(128),
  fecha     DATE
);

CREATE SEQUENCE seq_polizas START WITH 1 INCREMENT BY 1 NOCACHE;

CREATE OR REPLACE VIEW v_polizas_vigentes AS
  SELECT p.poliza_id, p.numero, c.nombre
    FROM polizas p JOIN clientes c ON c.cliente_id = p.cliente_id
   WHERE p.estado = 'VIGENTE';

CREATE OR REPLACE SYNONYM cli FOR clientes;

-- Auditoría con el usuario de la sesión: con un pool de conexiones registraría el usuario del pool.
CREATE OR REPLACE TRIGGER trg_polizas_aud
AFTER INSERT OR UPDATE OR DELETE ON polizas
FOR EACH ROW
DECLARE
  v_op VARCHAR2(1);
BEGIN
  v_op := CASE WHEN INSERTING THEN 'I' WHEN UPDATING THEN 'U' ELSE 'D' END;
  INSERT INTO auditoria (tabla, operacion, clave, usuario, terminal, fecha)
  VALUES ('POLIZAS', v_op, NVL(:new.poliza_id, :old.poliza_id), USER,
          SYS_CONTEXT('USERENV', 'TERMINAL'), SYSDATE);
END;
/

CREATE OR REPLACE TRIGGER trg_polizas_bi
BEFORE INSERT ON polizas
FOR EACH ROW
WHEN (new.poliza_id IS NULL)
BEGIN
  :new.poliza_id := seq_polizas.NEXTVAL;
END;
/

-- Paquete con estado: g_usuario (especificación) y g_contador, g_ids (cuerpo).
CREATE OR REPLACE PACKAGE pkg_sesion AS
  g_usuario      VARCHAR2(128);
  c_max_intentos CONSTANT PLS_INTEGER := 3;
  e_bloqueada    EXCEPTION;
  TYPE t_ids IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  CURSOR c_polizas (p_cliente NUMBER) IS
    SELECT poliza_id FROM polizas WHERE cliente_id = p_cliente;
  PROCEDURE iniciar;
  FUNCTION contador RETURN NUMBER;
END pkg_sesion;
/

CREATE OR REPLACE PACKAGE BODY pkg_sesion AS
  g_contador NUMBER := 0;
  g_ids      t_ids;

  PROCEDURE registrar (p_texto VARCHAR2) IS
  BEGIN
    g_contador := g_contador + 1;
  END registrar;

  PROCEDURE iniciar IS
  BEGIN
    g_usuario := SYS_CONTEXT('USERENV', 'SESSION_USER');
    registrar('inicio');
  END iniciar;

  FUNCTION contador RETURN NUMBER IS
  BEGIN
    RETURN g_contador;
  END contador;
BEGIN
  g_usuario := USER;
END pkg_sesion;
/

-- Bloqueo explícito, SELECT FOR UPDATE NOWAIT, SQL dinámico y COMMIT dentro del procedimiento.
CREATE OR REPLACE PROCEDURE prc_anular_poliza (p_poliza_id NUMBER, p_tabla VARCHAR2) IS
  v_lock   INTEGER;
  v_numero polizas.numero%TYPE;
BEGIN
  v_lock := DBMS_LOCK.REQUEST(p_poliza_id, DBMS_LOCK.X_MODE, 5, TRUE);
  SELECT numero INTO v_numero FROM polizas WHERE poliza_id = p_poliza_id FOR UPDATE NOWAIT;
  EXECUTE IMMEDIATE 'UPDATE ' || p_tabla || ' SET estado = ''ANULADA'' WHERE poliza_id = :1'
    USING p_poliza_id;
  pkg_sesion.iniciar;
  COMMIT;
END prc_anular_poliza;
/

-- Inválida a propósito: la tabla no existe.
CREATE OR REPLACE FUNCTION fnc_invalida RETURN NUMBER IS
  v NUMBER;
BEGIN
  SELECT COUNT(*) INTO v FROM tabla_que_no_existe;
  RETURN v;
END fnc_invalida;
/

-- Envuelta (wrap): el texto en el diccionario no es legible.
BEGIN
  DBMS_DDL.CREATE_WRAPPED('CREATE OR REPLACE PROCEDURE lx_sint.prc_envuelto IS BEGIN NULL; END;');
END;
/

CREATE OR REPLACE TYPE t_monto AS OBJECT (
  importe NUMBER(12,2),
  moneda  VARCHAR2(3),
  MEMBER FUNCTION en_texto RETURN VARCHAR2
);
/

CREATE OR REPLACE TYPE BODY t_monto AS
  MEMBER FUNCTION en_texto RETURN VARCHAR2 IS
  BEGIN
    RETURN moneda || ' ' || TO_CHAR(importe, 'FM999G999G990D00');
  END en_texto;
END;
/
