# formstoweb — Resumen de decisiones (hasta 2026-12-08)

Resumen del chat "Negocio pequeño para la vejez". Complementa el `context.md` de `legacy-extractor`.

## 1. Idea de negocio
Migración por módulos de sistemas Oracle Forms/Reports de aseguradoras (por ejemplo, Acsel/X) a tecnologías web, reutilizando al máximo las reglas de negocio en PL/SQL. El cliente se queda con el código.
- Las aseguradoras con Acsel/X pueden modificar y personalizar el sistema (confirmado por experiencia de Mario en más de 3 aseguradoras).
- Versiones de Forms en el mercado objetivo: mayoría 11g, algunas 14c (por confirmar con cada cliente).
- Posible incorporación de 2 socios para el desarrollo.

## 2. Enfoque técnico
- **La base de datos y los paquetes PL/SQL no se reescriben**: la API los invoca. Solo se reimplementan las reglas que viven en triggers del formulario.
- **Migración por módulos** (patrón Strangler Fig), empezando por módulos de bajo riesgo (consulta de pólizas o siniestros).
- **Modo sombra**: se ejecutan las mismas entradas en el sistema antiguo y en el nuevo y se comparan los resultados. Es el principal argumento de venta.
- **legacy-extractor**: herramienta propia, determinista y sin IA, que extrae y documenta formularios, menús, librerías, reportes y la base de datos, y genera manifiestos para migrar con Claude Code.
- **Conversión oficial**: `frmf2xml` y `frmcmp_batch` verificados en una VM local con Forms 12.2.1.4. `rwconverter` (reportes) se ejecutará en el entorno del cliente con su licencia.
- Riesgos técnicos a revisar en cada proyecto: auditoría con `USER` en la base de datos (se rompe con pool de conexiones), estado en variables de paquetes PL/SQL, bloqueo de registros, transacciones entre bloques, seguridad en menús y reportes `.rdf`.

## 3. Oferta: tres opciones con recomendación
En cada diagnóstico se cotizan tres opciones, siempre con una recomendación escrita:
1. **APEX**: menor costo y plazo, ideal para pantallas internas si el cliente seguirá con Oracle.
2. **React + NestJS**: mejor para portales de corredores y clientes, experiencia personalizada, menor dependencia de Oracle y mercado de talento más amplio.
3. **Híbrida**: APEX para pantallas internas y React + NestJS para canales externos.

La misma base en las tres: PL/SQL reutilizado y validación con modo sombra. Comparación con criterios escritos y costo a 3–5 años.

**Condiciones:** reconocer cuándo APEX es mejor para el cliente. Mario debe actualizarse en APEX 23+ antes de ofrecerlo (su experiencia es 4.x y 19.x).

## 4. Criterios React + NestJS frente a APEX
- APEX gana en: costo de licencia (incluido con la base de datos), velocidad, equipo PL/SQL existente, una sola capa, migración asistida por Oracle. Con ORDS también expone APIs REST.
- React + NestJS gana en: portales externos y móvil, experiencia de usuario, reducir dependencia de Oracle, flujo moderno (Git, pruebas, CI/CD), talento disponible, integraciones.
- Pregunta clave para el cliente: ¿quiere depender más o menos de Oracle en los próximos 10 años?
- La preferencia personal por React no es un argumento de venta.

## 5. Precios (ilustrativos, por validar; tarifa supuesta $40–60/hora)
- **Diagnóstico de un módulo con las tres opciones:** 60–90 horas → **$3,500–5,000**. Primer cliente: **$3,000–3,500**.
  - 100% descontable de la implementación si se contrata dentro de 90 días.
  - Pago al inicio o 50/50; el informe es del cliente aunque no contrate.
  - Módulos adicionales con descuento.
- **Migración de un módulo (ej. usuarios):** pequeño (3–5 formularios) $5,000–9,000; mediano (6–12) $9,000–18,000. Precio fijo solo después del diagnóstico, con 20–30% de margen para imprevistos y pagos por hitos.
- **Soporte posterior:** $500–1,500 al mes por módulo.

## 6. Argumentos de venta
Frente a "Acsel/X funciona y no pago nada más":
1. Costos ocultos: escasez de desarrolladores Forms, dependencia de pocas personas, tiempo de cada cambio.
2. Soporte y seguridad: plazos de soporte de Forms/Reports 12c (verificar fechas vigentes); 11g mucho más antiguo.
3. Talento: mercado de Forms en reducción.
4. Capacidad de negocio: portales para corredores, autoservicio, móvil e integraciones.
5. Experiencia del usuario interno.

Estructura de la reunión (30 min): 10 de preguntas, 10 de demo (Forms vs. React y tabla del modo sombra), 5 de propuesta (diagnóstico pagado), 5 de objeciones. Llevar un solo argumento principal según las respuestas del cliente.

## 7. Modelo de negocio con 3 socios
- Ingresos: diagnóstico (precio fijo), migración por módulo, soporte mensual y, a futuro, licencia de la herramienta.
- Roles sugeridos: Mario (dirección técnica y relación con aseguradoras), socio 2 (NestJS y PL/SQL), socio 3 (React y calidad).
- Antes del primer cliente: sociedad formal, pacto de socios, vesting, propiedad intelectual de la sociedad y reglas de reparto. Consultar abogado y contador.

## 8. Pendientes
- Demo local `formstoreact` (React + NestJS) con modo sombra sobre el módulo ORDERS de muestra.
- Continuar `legacy-extractor` desde el paso 6 (base de datos y riesgos).
- Validar el paso 5 (reportes) con XML real de `rwconverter` del primer cliente.
- Confirmar con cada cliente: versión de Forms, condiciones del contrato de Acsel/X y juego de caracteres (`NLS_LANG`).
- Actualizarse en APEX 23+.
- Identificar la aseguradora objetivo y conseguir la reunión.
