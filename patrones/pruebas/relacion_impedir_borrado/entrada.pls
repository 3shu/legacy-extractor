DECLARE
  Dummy_Define CHAR(1);
  CURSOR detalle_cur IS
    SELECT 1 FROM detalle d
    WHERE d.clave = :B_MAESTRO.CLAVE AND d.clave2 = :B_MAESTRO.CLAVE2;
BEGIN
  OPEN detalle_cur;
  FETCH detalle_cur INTO Dummy_Define;
  IF ( detalle_cur%found ) THEN
    Message('Cannot delete master record when matching detail records exist.');
    CLOSE detalle_cur;
    RAISE Form_Trigger_Failure;
  END IF;
  CLOSE detalle_cur;
END;
