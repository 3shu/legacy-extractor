CREATE OR REPLACE PACKAGE BODY LX_SINT_PKG AS

-- Origen: UNIDAD:CALCULAR_DESCUENTO
PROCEDURE CALCULAR_DESCUENTO(p IN OUT NUMBER) IS
  v_tope NUMBER;
BEGIN
  SELECT MAX(precio) INTO v_tope FROM lx_productos;
  IF p > v_tope THEN
    p := v_tope;
  END IF;
END;

-- Origen: TRIGGER:B01.PRE-INSERT
PROCEDURE B01_PRE_INSERT(p_codigo IN OUT NUMBER) IS
BEGIN
SELECT lx_seq.NEXTVAL INTO p_codigo FROM DUAL;
END;

-- Origen: TRIGGER:B01.CODIGO.WHEN-VALIDATE-ITEM
PROCEDURE B01_CODIGO_WHEN_VALIDATE_ITEM(p_codigo IN OUT NUMBER, p_precio IN OUT NUMBER, p_total IN OUT NUMBER) IS
  v_lx_mensaje VARCHAR2(4000);
  CURSOR c IS SELECT precio FROM lx_productos WHERE codigo = p_codigo;
  v_precio NUMBER;
BEGIN
  OPEN c;
  FETCH c INTO v_precio;
  IF c%NOTFOUND THEN
    v_lx_mensaje := 'Producto inexistente';
    CLOSE c;
    RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje);
  END IF;
  CLOSE c;
  p_precio := pkg_lx.precio(p_codigo);
  p_total := p_total + 1;
END;

-- Origen: TRIGGER:B01.PRECIO.WHEN-VALIDATE-ITEM
PROCEDURE B01_PRECIO_WHEN_VALIDATE_ITEM(p_precio IN OUT NUMBER, p_codigo IN NUMBER) IS
BEGIN
SELECT precio INTO p_precio FROM lx_productos WHERE codigo = p_codigo;
CALCULAR_DESCUENTO(p_precio);
END;

-- Origen: TRIGGER:B01.CODIGO_PROVEEDOR_ALTERNO.WHEN-VALIDATE-ITEM
PROCEDURE B01_CODIGO_PROVEEDOR_ALTE_465C(p_codigo_proveedor_alterno IN NUMBER, p_total IN OUT NUMBER) IS
  v_lx_mensaje VARCHAR2(4000);
BEGIN
IF p_codigo_proveedor_alterno IS NULL THEN
  RAISE_APPLICATION_ERROR(-20000, v_lx_mensaje);
END IF;
SELECT COUNT(*) INTO p_total FROM lx_productos WHERE codigo = p_codigo_proveedor_alterno;
END;

END LX_SINT_PKG;
/
