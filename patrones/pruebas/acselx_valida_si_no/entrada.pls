PROCEDURE v1 IS
BEGIN
IF NVL ( :blq.campo1 , 'texto1' ) NOT IN ( 'texto2' , 'texto3' ) THEN
MESSAGE ( v2 . v3 ( 'texto4' , 1 , 'texto5' , 'texto6' , 'texto7' ) ) ;
RAISE FORM_TRIGGER_FAILURE ;
END IF ;
END ;
