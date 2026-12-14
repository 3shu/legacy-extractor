Paso a paso (desde legacy-extractor/)

1. Copiar las fuentes. Trabaja siempre sobre una copia, nunca sobre formstoreact.
mkdir -p clientes/formstoreact
cp -R ../formstoreact/legacy/forms clientes/formstoreact/fuentes

2. Llevar el conversor y las fuentes a la VM
ssh forms-vm-oracle 'mkdir -p /u01/lx'   # /u01/lx no existe tras la limpieza; scp no crea carpetas intermedias
scp -r convert/* forms-vm-oracle:/u01/lx/   # el contenido de convert/ (convertir.sh queda en /u01/lx)
scp -r clientes/formstoreact/fuentes forms-vm-oracle:/u01/lx/fuentes

3. Convertir en la VM
ssh forms-vm-oracle
cd /u01/lx
./convertir.sh --entrada fuentes --salida convertidos --dry-run   # muestra los 6 .fmb que convertiría
./convertir.sh --entrada fuentes --salida convertidos
cat convertidos/manifest_conversion.json   # los 6 deben salir con estado ok
exit
Si alguno falla, revisa su log en convertidos/logs/.

4. Traer los XML a la Mac
scp -r forms-vm-oracle:/u01/lx/convertidos clientes/formstoreact/convertidos
diff -rq clientes/formstoreact/convertidos ../muestras-xml   # solo deberían diferir logs/ y el manifiesto

5. Base de datos (opcional). Sin este paso, las tablas que no se encuentran aparecen en las preguntas abiertas.
docker compose --env-file .env -f docker/compose.yaml up -d
# si el puerto 1522 no responde, abre el túnel de Colima que está en context.md §5
.venv/bin/legacy-extractor db-extraer --salida clientes/formstoreact/convertidos/bd --esquemas APP_DATA

6. Analizar
.venv/bin/legacy-extractor todo --entrada clientes/formstoreact/convertidos --salida clientes/formstoreact/salida
echo $?   # 0 = sin errores

7. Validar el modelo
.venv/bin/legacy-extractor validar-modelo clientes/formstoreact/salida

8. Comprobar idempotencia. Una segunda ejecución sin caché debe dar exactamente la misma salida.
.venv/bin/legacy-extractor analizar --entrada clientes/formstoreact/convertidos --salida clientes/formstoreact/salida2 --sin-cache
.venv/bin/legacy-extractor comparar clientes/formstoreact/salida clientes/formstoreact/salida2
Debe decir que no hay diferencias. Luego puedes borrar salida2/.

9. Revisar la salida (en clientes/formstoreact/salida/)
- reporte_ejecucion.json: archivos procesados, errores y avisos.
- docs/INVENTARIO.md, docs/COMPLEJIDAD.md, docs/RIESGOS.md.
- docs/PREGUNTAS_ABIERTAS.md: lo que habría que pedirle al cliente.
- docs/artefactos/formulario/: la ficha de ORDERS.
- migracion/manifiesto_<MOD>.md: lo que se entregaría para migrar a NestJS + React.
- grafo/grafo.dot: para verlo como imagen, dot -Tsvg grafo.dot > grafo.svg (si tienes graphviz).

10. Informe por módulo (paso 10)
- informes/RESUMEN_CLIENTE.md: módulos con su estimación (horas SUPUESTO, calibradas con un solo módulo).
- informes/<MÓDULO>/BORRADOR.md y datos_informe.json: alcance, submódulos, riesgos y estimación, sin código fuente.
- Para el informe redactado, en Claude Code: /informe-migracion clientes/formstoreact/salida <MÓDULO>
  (escribe clientes/formstoreact/informes/INFORME_<MÓDULO>.md y solo lee informes/).
- Informe consolidado del cliente: /informe-migracion clientes/formstoreact/salida CLIENTE
  (escribe clientes/formstoreact/informes/INFORME_CLIENTE.md). Los INFORME_*.md quedan fuera de salida/
  porque cada ejecución de todo la borra.
- Con submódulos: agrega `submodulos` en tu modulos.yaml (ver config/modulos.ejemplo.yaml, módulo POLIZAS).

11. Variantes (opcional)
- Copia también los .fmb de fuentes/ dentro de convertidos/ y vuelve a ejecutar todo. Verás cómo se juntan el binario y el XML de cada formulario, y en el modelo quedan anotadas sus diferencias.
- Copia config/modulos.ejemplo.yaml a clientes/formstoreact/modulos.yaml, ajústalo y añade --modulos clientes/formstoreact/modulos.yaml a todo.

clientes/ y .env están en .gitignore. El proyecto no es un repositorio git todavía, así que eso aplicará cuando lo inicialices.
