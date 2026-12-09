PROCEDURE v1 IS
v2 VARCHAR2 ( 1 ) ;
v3 VARCHAR2 ( 2 ) ;
v4 VARCHAR2 ( 3 ) ;
v5 VARCHAR2 ( 4 ) ;
v6 VARCHAR2 ( 5 ) ;
v7 VARCHAR2 ( 6 ) ;
v8 VARCHAR2 ( 7 ) ;
v9 VARCHAR2 ( 8 ) ;
FUNCTION v10 ( v11 VARCHAR2 ) RETURN VARCHAR2 IS
v12 VARCHAR2 ( 9 ) ;
v13 VARCHAR2 ( 10 ) ;
v14 VARCHAR2 ( 11 ) ;
BEGIN
v15 := v16 ;
v17 := v18 ( v19 , v20 ) ;
WHILE v21 IS
NOT NULL LOOP
v22 := v23 ( v24 , v25 ) ;
IF ( v26 ( v27 , v28 ) = 'texto1' ) THEN
RETURN v29 ;
ELSE
v30 := v31 ( v32 ) ;
IF v33 IS
NOT NULL THEN
RETURN v34 ;
ELSE
v35 := v36 ( v37 , v38 ) ;
END IF ;
END IF ;
END LOOP
;
RETURN NULL ;
END v39 ;
BEGIN
v40 := :blq.campo1 ;
v41 := :blq.campo2 ;
v42 := :blq.campo3 ;
v43 := :blq.campo4 ;
v44 := :blq.campo5 ;
IF v45 NOT IN ( 'texto2' , 'texto3' ) THEN
IF v46 = v47 THEN
IF v48 = 'texto4' THEN
v49 := v50 ( v51 ) ;
IF v52 IS
NOT NULL THEN
GO_BLOCK ( v53 ) ;
v54 ;
CLEAR_BLOCK ( v55 ) ;
IF NOT ( :blq.campo6 = 'texto5' OR :blq.campo7 = 'texto6' ) THEN
RAISE FORM_TRIGGER_FAILURE ;
END IF ;
END IF ;
END IF ;
END IF ;
END IF ;
v56 := v57 ( v58 , v59 ) ;
WHILE v60 IS
NOT NULL LOOP
v61 := v62 ( v63 , v64 ) ;
IF v65 ( v66 , v67 ) <> 'texto7' THEN
GO_BLOCK ( v68 ) ;
v69 ;
CLEAR_BLOCK ( v70 ) ;
IF :blq.campo8 <> 'texto8' THEN
RAISE FORM_TRIGGER_FAILURE ;
END IF ;
END IF ;
v71 := v72 ( v73 , v74 ) ;
END LOOP
;
IF :blq.campo9 <> v75 THEN
GO_ITEM ( v76 ) ;
v77 ;
END IF ;
EXCEPTION WHEN FORM_TRIGGER_FAILURE THEN
IF :blq.campo10 <> v78 THEN
GO_ITEM ( v79 ) ;
END IF ;
RAISE ;
END v80 ;
