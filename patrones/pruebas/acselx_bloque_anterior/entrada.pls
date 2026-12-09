IF :blq.campo1 = 'texto1' THEN
CLEAR_RECORD ;
END IF ;
IF :blq.campo2 = 'texto2' THEN
PREVIOUS_BLOCK ;
ELSE
IF :blq.campo3 = 'texto3' THEN
v1 ( 'texto4' ) ;
ELSE
PREVIOUS_BLOCK ;
END IF ;
END IF ;
EXECUTE_QUERY ;
