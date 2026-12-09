SELECT NVL(MAX(linea), 0) + 1 INTO :B2.LINEA FROM detalle WHERE numpol = :B2.NUMPOL;
