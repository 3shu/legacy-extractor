# Levantar localmente una app React + NestJS

Hay dos apps con la misma estructura (`api/` NestJS + `web/` React/Vite):

| App | Carpeta | API | Web | Lee el `.env` de |
|---|---|---|---|---|
| Referencia (ORDERS de la cafetería) | `react/referencia/` | http://localhost:3100 | http://localhost:5273 | la raíz del proyecto |
| App de un cliente (p. ej. formstoreact) | `clientes/<cliente>/react/aplicacion/` | `LX_REACT_API_PORT` (3110 en formstoreact) | `LX_REACT_WEB_PORT` (5283) | `aplicacion/.env` |

Requisitos: Node 24 / npm 11 y Docker.

## 1. Base de datos (una vez por sesión de trabajo)

```bash
docker compose --env-file .env -f docker/compose.yaml up -d   # lx-oracle en el puerto 1522
docker ps --format '{{.Names}} {{.Status}}'                    # espera a que lx-oracle esté (healthy)
docker/usuarios_prueba.sh                                       # solo la primera vez: LX_VENDEDOR / LX_CONSULTA
```

Las contraseñas de los usuarios de prueba son `LX_PRUEBA_VENDEDOR_PASSWORD` y `LX_PRUEBA_CONSULTA_PASSWORD`, que están en `.env`.
No hay cuenta técnica: la API se conecta a Oracle con el usuario que inicia sesión.

## 2. Variables

Variables obligatorias en el `.env` que corresponda (ver la tabla):

```
LX_REACT_DB_DSN=localhost:1522/FREEPDB1
LX_REACT_API_PORT=3100            # 3110 en la app del cliente
LX_REACT_WEB_PORT=5273            # 5283 en la app del cliente
LX_REACT_SESION_MINUTOS=30
VITE_API_URL=http://localhost:3100
```

`VITE_API_URL` debe apuntar al puerto de la API, porque la cookie de sesión y CORS dependen de eso. Si estas variables ya
están exportadas en el shell, prevalecen sobre las del `.env`.

## 3. API y web (dos terminales)

```bash
# Terminal 1: API (compila y arranca; Swagger en <API>/api/docs)
cd react/referencia/api          # o clientes/<cliente>/react/aplicacion/api
npm ci                           # solo la primera vez o si cambia package-lock.json
npm run dev                      # = npm run build && npm start

# Terminal 2: web (Vite, recarga en caliente)
cd react/referencia/web          # o clientes/<cliente>/react/aplicacion/web
npm ci
npm run dev
```

Abre la URL de la web y entra con `LX_VENDEDOR` (puede cambiar el estado de las órdenes) o con `LX_CONSULTA` (solo lectura).
La API no recarga sola: tras cambiar algo en `api/src`, detén la API con Ctrl+C y vuelve a ejecutar `npm run dev`.

## 4. Detener

Ctrl+C en cada terminal. Si quedaron procesos en segundo plano:

```bash
lsof -nP -iTCP -sTCP:LISTEN | grep -E ':(3100|5273|3110|5283) '   # ver quién ocupa los puertos
kill <PID>
docker compose --env-file .env -f docker/compose.yaml stop        # opcional: detener la BD
```

## Problemas frecuentes

- **`Port 5273 is already in use`**: otra instancia sigue en marcha (`strictPort`). Detenla como se indica en el paso 4.
- **401 al entrar (ORA-01017)**: el usuario o la contraseña no son correctos, o no se ejecutó `docker/usuarios_prueba.sh`.
- **ORA-28000 / ORA-28001**: la cuenta está bloqueada o la contraseña caducó. Para corregirlo, vuelve a ejecutar `docker/usuarios_prueba.sh`.
- **Error de `tsc` con rutas que no existen**: `routeTree.gen.ts` está desactualizado. Ejecuta `npm run dev` (o `npx vite build`) en `web/` antes de `tsc`.
- **Modo sombra** (solo en la referencia): `.venv/bin/python react/referencia/sombra/sombra_orders.py`, con la API en marcha.
