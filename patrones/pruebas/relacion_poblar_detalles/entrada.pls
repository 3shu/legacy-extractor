DECLARE
  recstat     VARCHAR2(20) := :System.record_status;
  startitm    VARCHAR2(61) := :System.cursor_item;
  rel_id      Relation;
BEGIN
  IF ( recstat = 'NEW' or recstat = 'INSERT' ) THEN
    RETURN;
  END IF;
  IF ( (:B_MAESTRO.CLAVE is not null) OR (:B_MAESTRO.CLAVE2 is not null) ) THEN
    rel_id := Find_Relation('B_MAESTRO.B_MAESTRO_B_DETALLE');
    Query_Master_Details(rel_id, 'B_DETALLE');
  END IF;
  IF ( :System.cursor_item <> startitm ) THEN
    Go_Item(startitm);
    Check_Package_Failure;
  END IF;
END;
