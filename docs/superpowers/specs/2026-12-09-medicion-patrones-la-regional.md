# Medición de patrones repetidos: La Regional (desde XML)

Fecha: 2026-12-09. Paso 12a del [diseño del pipeline híbrido](2026-12-09-pipeline-hibrido-design.md).
Fuente: `clientes/La_Regional/salida/modelo/formulario/*.json` y `modelo/libreria/*.json`, generados con `todo` a partir
del XML de frmf2xml (Forms 12.2.1.4 sobre módulos 10.1.2.0.2) y los `.pld` de frmcmp_batch. Después de fusionar por `id` (18 fusiones).

**Normalización** (`legacy_extractor.plsql.lexer.significativos`, sin comentarios ni espacios): bind → `:B`, cadena → `'S'`,
número → `N`, identificador → `ID` salvo palabras clave PL/SQL (`analyzer.PALABRAS_CLAVE`) y nombres de `data/builtins.yaml`
(`builtins` exactos + `ignorar`), que se conservan en mayúsculas. Operadores y puntuación se conservan.
"Presente en ≥ k" = la forma aparece en k o más artefactos distintos. Solo cifras y formas normalizadas: sin código, tablas ni mensajes del cliente.

## Comparación con la medición anterior (lector binario)

| Medida | Binario (antes) | XML (ahora) |
|---|---:|---:|
| Formularios con triggers | 446 | 622 |
| Triggers con código | 20.220 | 24.052 |
| Líneas | 159.027 | 222.000 |
| Formas distintas | 4.743 | 5.683 |
| % triggers en formas de ≥ 2 formularios | 79,4 % | 80,1 % |
| % líneas en formas de ≥ 2 formularios | 59 % | 49,5 % |

Lectura: la proporción de triggers repetidos se mantiene (~80 %), pero la de **líneas** baja de 59 % a 49,5 %. Los
triggers que suma el XML (+3.832) traen +62.973 líneas: 16,4 líneas en promedio, frente a 7,9 de la medición binaria.
Lo repetido son triggers cortos; **la mitad de las líneas es lógica propia de cada formulario**.

**Triggers heredados sin código (no incluidos arriba):** 3.323 triggers del modelo no tienen `codigo` y tampoco
`no_extraido`. 1.827 son referencias a un módulo padre (`ParentModule`: FRMACSEL 1.750, STDACSEL 121, otro 2; sobre
todo KEY-PRVBLK, ON-ERROR, KEY-EXIT, ON-MESSAGE, WHEN-NEW-ITEM-INSTANCE, cada uno en 120–490 formularios) y 1.496
vienen de un objeto subclasificado (`SubclassSubObject="true"`). frmf2xml (DUMP=OVERRIDDEN) no vuelca su texto porque
vive en el módulo padre. Las 1.827 referencias a módulo padre son repetición por construcción: si se suman como forma repetida, el % de
triggers en formas de ≥ 2 formularios pasa de 80,1 % a 81,5 % (21.083 de 25.879). El extractor hoy no resuelve la herencia ni la marca: candidato para el paso 12b.

## Triggers

| Medida | Valor |
|---|---:|
| Elementos con código | 24.052 |
| Líneas | 222.000 |
| Formularios | 622 |
| Formas distintas | 5.683 |

| Forma presente en | % de elementos | % de líneas |
|---|---:|---:|
| ≥ 2 formularios | 80,1 % | 49,5 % |
| ≥ 5 formularios | 65,8 % | 30,9 % |
| ≥ 10 formularios | 61,1 % | 26,5 % |
| ≥ 20 formularios | 56,1 % | 22,4 % |

### Las 25 formas más frecuentes

| # | Formularios | Elementos | Trigger (más común) | Forma normalizada |
|---:|---:|---:|---|---|
| 1 | 446 | 3861 | KEY-DOWN | `NULL ;` |
| 2 | 337 | 1252 | KEY-LISTVAL | `LIST_VALUES ;` |
| 3 | 322 | 736 | KEY-NEXT-ITEM | `DO_KEY ( 'S' ) ;` |
| 4 | 278 | 735 | WHEN-BUTTON-PRESSED | `GO_BLOCK ( 'S' ) ; ID ;` |
| 5 | 235 | 645 | WHEN-BUTTON-PRESSED | `GO_BLOCK ( 'S' ) ;` |
| 6 | 213 | 482 | WHEN-VALIDATE-ITEM | `ID ;` |
| 7 | 190 | 510 | KEY-NEXT-ITEM | `IF :B IS NULL THEN DO_KEY ( 'S' ) ; ELSE NEXT_ITEM ; END IF ;` |
| 8 | 175 | 175 | WHEN-NEW-FORM-INSTANCE | `SET_APPLICATION_PROPERTY ( ID , 'S' ) ; GO_BLOCK ( 'S' ) ; ID ;` |
| 9 | 161 | 231 | WHEN-BUTTON-PRESSED | `HIDE_WINDOW ( 'S' ) ; GO_BLOCK ( 'S' ) ;` |
| 10 | 132 | 338 | KEY-DELREC | `ID ( 'S' ) ;` |
| 11 | 132 | 135 | ON-CLEAR-DETAILS | `BEGIN ID ; END ;` |
| 12 | 127 | 412 | KEY-NEXT-ITEM | `IF :B IS NULL THEN LIST_VALUES ; ELSE NEXT_ITEM ; END IF ;` |
| 13 | 122 | 206 | PRE-INSERT | `:B := :B ;` |
| 14 | 108 | 189 | WHEN-BUTTON-PRESSED | `HIDE_WINDOW ( 'S' ) ; GO_BLOCK ( 'S' ) ; ID ;` |
| 15 | 95 | 133 | ON-POPULATE-DETAILS | `DECLARE ID VARCHAR2 ( N ) := :B ; ID VARCHAR2 ( N ) := :B ; ID ID ; BEGIN IF ( ID = 'S' OR ID = 'S' ) THEN RETURN ; END IF ; IF ( ( :B IS NO …` |
| 16 | 91 | 111 | KEY-EXIT | `CLEAR_RECORD ; GO_BLOCK ( 'S' ) ; ID ;` |
| 17 | 90 | 100 | WHEN-BUTTON-PRESSED | `EXIT_FORM ;` |
| 18 | 86 | 137 | KEY-NEXT-ITEM | `NEXT_ITEM ;` |
| 19 | 85 | 178 | POST-BLOCK | `ID ( 'S' , 'S' ) ;` |
| 20 | 84 | 128 | PRE-INSERT | `:B := :B ; :B := :B ;` |
| 21 | 76 | 114 | KEY-DELREC | `IF :B = 'S' THEN CLEAR_RECORD ; ELSE ID ( 'S' ) ; END IF ;` |
| 22 | 71 | 119 | KEY-NXTBLK | `ID ; GO_BLOCK ( 'S' ) ; ID ;` |
| 23 | 71 | 102 | KEY-EXEQRY | `GO_BLOCK ( 'S' ) ; EXECUTE_QUERY ;` |
| 24 | 70 | 150 | PRE-BLOCK | `ID ( 'S' , 'S' ) ; ID ( 'S' , 'S' ) ; ID ( 'S' , 'S' ) ; ID ( 'S' , 'S' ) ; ID ( 'S' , 'S' ) ; ID ( 'S' , 'S' ) ; ID ( 'S' , 'S' ) ; ID ( 'S …` |
| 25 | 57 | 61 | KEY-CREREC | `GO_BLOCK ( 'S' ) ; CLEAR_BLOCK ( ID ) ;` |

## Unidades de programa de los formularios

| Medida | Valor |
|---|---:|
| Elementos con código | 4.194 |
| Líneas | 133.245 |
| Formularios | 581 |
| Formas distintas | 1.452 |

| Forma presente en | % de elementos | % de líneas |
|---|---:|---:|
| ≥ 2 formularios | 72,1 % | 55,1 % |
| ≥ 5 formularios | 56,4 % | 41,1 % |
| ≥ 10 formularios | 53,5 % | 39,4 % |
| ≥ 20 formularios | 51,3 % | 37,3 % |

### Las 25 formas más frecuentes

| # | Formularios | Elementos | Tipo (más común) | Forma normalizada |
|---:|---:|---:|---|---|
| 1 | 463 | 463 | procedimiento | `PROCEDURE ID IS ID VARCHAR2 ( N ) ; BEGIN ID := :B ; :B := 'S' ; EXECUTE_QUERY ; :B := ID ; EXCEPTION WHEN FORM_TRIGGER_FAILURE THEN :B := I …` |
| 2 | 462 | 462 | procedimiento | `PROCEDURE ID IS ID VARCHAR2 ( N ) ; BEGIN ID := :B ; :B := 'S' ; COMMIT_FORM ; :B := ID ; EXCEPTION WHEN FORM_TRIGGER_FAILURE THEN :B := ID  …` |
| 3 | 362 | 366 | funcion | `FUNCTION ID ( ID VARCHAR2 ) RETURN NUMBER IS BEGIN SET_ALERT_PROPERTY ( 'S' , ID , ID ) ; RETURN ( SHOW_ALERT ( 'S' ) ) ; END ;` |
| 4 | 313 | 313 | procedimiento | `PROCEDURE ID ( ID IN VARCHAR2 ) IS ID NUMBER ; BEGIN IF ID = 'S' THEN ID := ID ( 'S' ) ; IF ID = ID THEN IF :B IN ( 'S' , 'S' ) THEN CLEAR_R …` |
| 5 | 134 | 134 | procedimiento | `PROCEDURE ID ( ID ID , ID VARCHAR2 ) IS ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; BEGIN ID := ID ( ID , ID ) ; ID := :B ; IF ID = 'S' THEN GO_ …` |
| 6 | 134 | 134 | procedimiento | `PROCEDURE ID IS BEGIN IF NOT ( FORM_SUCCESS ) THEN RAISE FORM_TRIGGER_FAILURE ; END IF ; END ;` |
| 7 | 98 | 98 | procedimiento | `PROCEDURE ID IS ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID V …` |
| 8 | 38 | 38 | procedimiento | `PROCEDURE ID ( ID IN VARCHAR2 ) IS ID NUMBER ; BEGIN IF ID = 'S' THEN ID := ID ( 'S' ) ; END IF ; IF ID = ID THEN IF :B IN ( 'S' , 'S' ) THE …` |
| 9 | 36 | 36 | procedimiento | `PROCEDURE ID ( ID IN VARCHAR2 ) IS ID VARCHAR2 ( N ) := NULL ; ID NUMBER ( N ) := N ; BEGIN IF ID IS NULL AND INSTR ( ID , 'S' ) > N THEN IF …` |
| 10 | 36 | 36 | procedimiento | `PROCEDURE ID IS ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID VARCHAR2 ( N ) ; ID V …` |
| 11 | 29 | 29 | procedimiento | `PROCEDURE ID IS BEGIN IF NVL ( :B , 'S' ) NOT IN ( 'S' , 'S' ) THEN MESSAGE ( ID . ID ( 'S' , N , 'S' , 'S' , 'S' ) ) ; RAISE FORM_TRIGGER_F …` |
| 12 | 23 | 23 | procedimiento | `PROCEDURE ID ( ID VARCHAR2 , ID VARCHAR2 ) IS ID ID ; BEGIN ID := FIND_ITEM ( ID ) ; IF ID = 'S' THEN ID ( ID , ID , ID ) ; ELSIF ID = 'S' T …` |
| 13 | 21 | 21 | procedimiento | `PROCEDURE ID ( ID IN VARCHAR2 ) IS ID NUMBER ; BEGIN IF ID = 'S' THEN ID := ID ( ID . ID ( 'S' , N , NULL , NULL , NULL ) , 'S' ) ; IF ID =  …` |
| 14 | 19 | 19 | procedimiento | `PROCEDURE ID ( ID IN VARCHAR2 ) IS ID VARCHAR2 ( N ) := NULL ; ID NUMBER ( N ) := N ; ID VARCHAR2 ( N ) := NULL ; BEGIN ID . ID ; IF ID IS N …` |
| 15 | 18 | 22 | procedimiento | `PROCEDURE ID IS BEGIN NULL ; END ;` |
| 16 | 13 | 13 | funcion | `FUNCTION ID RETURN BOOLEAN IS ID VARCHAR2 ( N ) ; BEGIN DEFAULT_VALUE ( 'S' , 'S' ) ; IF :B = 'S' THEN ERASE ( 'S' ) ; ID . ID ( 'S' , ID )  …` |
| 17 | 13 | 13 | procedimiento | `PROCEDURE ID ( ID NUMBER ) IS ID ID ; ID NUMBER ; ID VARCHAR2 ( N ) := 'S' ; ID VARCHAR2 ( N ) := 'S' ; ID VARCHAR2 ( N ) := TO_CHAR ( ID )  …` |
| 18 | 11 | 11 | funcion | `FUNCTION ID ( ID VARCHAR2 , ID NUMBER , ID VARCHAR2 , ID VARCHAR2 , ID VARCHAR2 ) RETURN VARCHAR2 IS ID VARCHAR2 ( N ) ; BEGIN BEGIN SELECT  …` |
| 19 | 10 | 11 | procedimiento | `PROCEDURE ID IS BEGIN GO_BLOCK ( 'S' ) ; ID ; WHILE :B != :B LOOP NEXT_RECORD ; END LOOP ; GO_BLOCK ( 'S' ) ; END ;` |
| 20 | 8 | 8 | procedimiento | `PROCEDURE ID ( ID IN VARCHAR2 ) IS ID NUMBER ; BEGIN IF ID = 'S' THEN ID := ID ( 'S' ) ; END IF ; IF ID = ID THEN IF :B IN ( 'S' , 'S' ) THE …` |
| 21 | 8 | 8 | procedimiento | `PROCEDURE ID ( ID NUMBER ) IS BEGIN FIRST_RECORD ; LOOP EXIT WHEN ( :B = ID OR :B = 'S' ) ; NEXT_RECORD ; END LOOP ; END ;` |
| 22 | 8 | 8 | procedimiento | `PROCEDURE ID ( ID VARCHAR2 , ID VARCHAR2 ) IS ID ID ; ID NUMBER ; ID VARCHAR2 ( N ) := 'S' ; BEGIN DECLARE CURSOR ID IS SELECT ID . ID FROM  …` |
| 23 | 7 | 7 | procedimiento | `PROCEDURE ID IS BEGIN :B := :B ; GO_BLOCK ( 'S' ) ; ID ; GO_BLOCK ( 'S' ) ; END ;` |
| 24 | 6 | 6 | procedimiento | `PROCEDURE ID ( ID IN VARCHAR2 ) IS ID VARCHAR2 ( N ) := NULL ; ID NUMBER ( N ) := N ; ID VARCHAR2 ( N ) := NULL ; BEGIN IF ID IS NULL AND IN …` |
| 25 | 6 | 6 | procedimiento | `PROCEDURE ID ( ID VARCHAR2 ) IS BEGIN IF SHOW_LOV ( ID , N , N ) THEN NULL ; END IF ; END ;` |

## Unidades de programa de las librerías .pll

| Medida | Valor |
|---|---:|
| Elementos con código | 233 |
| Líneas | 25.716 |
| Librerías | 16 |
| Formas distintas | 153 |

| Forma presente en | % de elementos | % de líneas |
|---|---:|---:|
| ≥ 2 librerías | 49,8 % | 16,3 % |
| ≥ 5 librerías | 6,9 % | 0,6 % |
| ≥ 10 librerías | 0,0 % | 0,0 % |
| ≥ 20 librerías | 0,0 % | 0,0 % |

44 de 233 unidades de librería tienen una forma que también aparece como unidad de programa de algún formulario (copias locales del código de librería).

### Las 10 formas más frecuentes

| # | Librerías | Elementos | Tipo (más común) | Forma normalizada |
|---:|---:|---:|---|---|
| 1 | 6 | 6 | funcion | `FUNCTION ID ( ID VARCHAR2 , ID VARCHAR2 ) RETURN VARCHAR2 IS ID VARCHAR2 ( N ) ; BEGIN BEGIN SELECT ID INTO ID FROM ID WHERE ID = ID AND ID  …` |
| 2 | 5 | 10 | funcion | `FUNCTION ID ( ID VARCHAR2 ) RETURN NUMBER IS BEGIN SET_ALERT_PROPERTY ( 'S' , ID , ID ) ; RETURN ( SHOW_ALERT ( 'S' ) ) ; END ;` |
| 3 | 4 | 10 | procedimiento | `PROCEDURE ID ( ID VARCHAR2 , ID VARCHAR2 ) IS ID ID ; BEGIN ID := FIND_BLOCK ( ID ) ; IF ID = 'S' THEN ID ( ID , ID , ID ) ; ELSIF ID = 'S'  …` |
| 4 | 4 | 8 | procedimiento | `PROCEDURE ID ( ID VARCHAR2 , ID VARCHAR2 ) IS ID ID ; BEGIN ID := FIND_ITEM ( ID ) ; IF ID = 'S' THEN ID ( ID , ID , ID ) ; ELSIF ID = 'S' T …` |
| 5 | 4 | 4 | funcion | `FUNCTION ID ( ID VARCHAR2 , ID VARCHAR2 ) RETURN NUMBER IS ID VARCHAR2 ( N ) ; BEGIN BEGIN SELECT ID INTO ID FROM ID WHERE ID = ID AND ID =  …` |
| 6 | 4 | 4 | paquete_especificacion | `PACKAGE ID IS PROCEDURE ID ( ID NUMBER := N ) ; PROCEDURE ID ; PROCEDURE ID ; END ID ;` |
| 7 | 3 | 3 | funcion | `FUNCTION ID ( ID DATE , ID DATE , ID VARCHAR2 ) RETURN NUMBER IS ID NUMBER ( N ) ; ID NUMBER ( N , N ) ; BEGIN ID := FLOOR ( ( ID - ID ) / N …` |
| 8 | 3 | 3 | funcion | `FUNCTION ID ( ID NUMBER ) RETURN VARCHAR2 IS BEGIN IF ID = N THEN RETURN ( 'S' ) ; END IF ; IF ID = N THEN RETURN ( 'S' ) ; END IF ; IF ID = …` |
| 9 | 3 | 3 | funcion | `FUNCTION ID ( ID VARCHAR2 ) RETURN VARCHAR2 IS ID VARCHAR2 ( N ) := 'S' ; BEGIN SELECT ID INTO ID FROM ID WHERE ID = ID ; RETURN ( ID ) ; EX …` |
| 10 | 3 | 3 | funcion | `FUNCTION ID ( ID VARCHAR2 ) RETURN VARCHAR2 IS ID VARCHAR2 ( N ) := NULL ; BEGIN BEGIN SELECT REPLACE ( REPLACE ( REPLACE ( ID , 'S' , 'S' ) …` |
