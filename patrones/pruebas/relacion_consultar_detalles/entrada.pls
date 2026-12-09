PROCEDURE v1 ( v2 v3 , v4 VARCHAR2 ) IS
v5 VARCHAR2 ( 1 ) ;
v6 VARCHAR2 ( 2 ) ;
BEGIN
v7 := v8 ( v9 , v10 ) ;
v11 := :blq.campo1 ;
IF v12 = 'texto1' THEN
GO_BLOCK ( v13 ) ;
v14 ;
:blq.campo2 := 'texto2' ;
EXECUTE_QUERY ;
:blq.campo3 := v15 ;
ELSE
v16 ( v17 , v18 , v19 ) ;
END IF ;
EXCEPTION WHEN FORM_TRIGGER_FAILURE THEN
:blq.campo4 := v20 ;
RAISE ;
END v21 ;
