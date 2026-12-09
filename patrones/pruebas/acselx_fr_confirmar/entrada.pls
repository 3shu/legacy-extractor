PROCEDURE v1 ( v2 IN VARCHAR2 ) IS
v3 NUMBER ;
BEGIN
IF v4 = 'texto1' THEN
v5 := v6 ( 'texto2' ) ;
IF v7 = v8 THEN
IF :blq.campo1 IN ( 'texto3' , 'texto4' ) THEN
CLEAR_RECORD ;
ELSE
DELETE_RECORD ;
END IF ;
v9 ;
ELSIF v10 = v11 THEN
NULL ;
END IF ;
ELSIF v12 = 'texto5' THEN
v13 := v14 ( 'texto6' ) ;
IF v15 = v16 THEN
v17 ;
ELSIF v18 = v19 THEN
NULL ;
END IF ;
END IF ;
END ;
