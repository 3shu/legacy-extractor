PROCEDURE v1 IS
v2 VARCHAR2 ( 1 ) ;
BEGIN
v3 := :blq.campo1 ;
:blq.campo2 := 'texto1' ;
EXECUTE_QUERY ;
:blq.campo3 := v4 ;
EXCEPTION WHEN FORM_TRIGGER_FAILURE THEN
:blq.campo4 := v5 ;
RAISE ;
END v6 ;
