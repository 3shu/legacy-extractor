IF :blq.campo1 = 'texto1' THEN
IF :blq.campo2 IN ( 'texto2' , 'texto3' ) AND :blq.campo3 LIKE 'texto4' THEN
CLEAR_RECORD ;
END IF ;
IF :blq.campo4 = 'texto5' THEN
v1 ( 'texto6' ) ;
ELSE
EXIT_FORM ( v2 ) ;
END IF ;
ELSE
EXIT_FORM ( v3 ) ;
END IF ;
