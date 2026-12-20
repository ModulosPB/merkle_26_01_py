# Kit del alumno · API de procesamiento de prompts

Tu tarea es programar **el frontend**: la aplicación web que llama a esta API REST.
La API (servidor + base de datos) ya está hecha y se ejecuta en tu ordenador con Docker.

La API recibe un CSV con preguntas, las envía una a una a **OpenAI** respetando el límite
de peticiones y guarda las respuestas. Tu frontend debe permitir subir el CSV, lanzar el
procesamiento, ver el progreso y leer las respuestas.

## 1. Requisitos

- **Docker Desktop** (Windows/Mac) o Docker Engine con el plugin Compose (Linux).
  Comprueba: `docker compose version`
- La **clave de OpenAI del curso** que te dará el profesor.

## 2. Arrancar

1. Copia `.env.example` como `.env` y pon tu clave:

   ```powershell
   Copy-Item .env.example .env      # Windows PowerShell
   # cp .env.example .env           # Linux / Mac
   ```

   ```
   OPENAI_API_KEY=la-clave-que-te-ha-dado-el-profesor
   ```

2. Arranca:

   ```bash
   docker compose up -d
   ```

   La primera vez descarga imágenes (unos minutos). Si el profesor te ha dado la imagen
   en un fichero `.tar`, cárgala antes con `docker load -i procesamientoia-api.tar`.

3. Comprueba que está viva (debe responder **401**, es lo correcto: pide usuario):

   ```bash
   curl.exe -i http://localhost:8080/auth/me
   ```

4. Abre la documentación interactiva: <http://localhost:8080/docs>
   Pulsa **Authorize**, entra con `admin` / `admin` y prueba las rutas desde el navegador.

> `docker compose ps` debe mostrar `api` y `postgres` en estado `healthy`/`running`.
> Si algo falla: `docker compose logs api`.

## 3. Datos de ejemplo ya cargados

La primera vez que arranca, la base de datos trae **4 trabajos de ejemplo** para que
puedas diseñar la interfaz sin gastar ni una llamada a OpenAI:

| Trabajo | Estado | Para qué sirve |
|---|---|---|
| Demo · AutoNova en España | `FINALIZADO` | Respuestas con **Markdown** (títulos, listas, tabla) |
| Demo · Con errores de OpenAI | `FINALIZADO_CON_ERRORES` | Prompts en `ERROR` con mensajes reales (429 y 401) |
| Demo · En curso | `PROCESANDO` | Barra de progreso (nunca avanza: es un dato fijo) |
| Demo · Listo para procesar | `PENDIENTE` | Si lo procesas, **sí llama a OpenAI** (3 preguntas) |

Las respuestas de los trabajos de ejemplo están escritas a mano; no las ha generado OpenAI.

## 4. Direcciones y credenciales

| Qué | Dirección |
|---|---|
| API | `http://localhost:8080` |
| Documentación (Swagger) | `http://localhost:8080/docs` |
| PostgreSQL (DBeaver, opcional) | host `127.0.0.1`, puerto `5433`, base `procesamientoia`, usuario `alumno`, contraseña `alumno` |

| Usuario | Contraseña | Rol | Puede |
|---|---|---|---|
| `admin` | `admin` | `ROLE_ADMIN` | Todo: importar CSV y procesar trabajos |
| `user` | `user` | `ROLE_USER` | Solo consultar |

La autenticación es **HTTP Basic**: cabecera `Authorization: Basic base64(usuario:contraseña)`.

CORS está abierto para `localhost` y `127.0.0.1` en los puertos 5173 (Vite), 3000 (Next/React),
4200 (Angular), 4173 y 8081. Si tu servidor de desarrollo usa otro puerto, avisa al profesor
o cámbialo en `docker-compose.yml` (variable `CORS_ALLOWED_ORIGINS`).

## 5. Qué debe hacer tu frontend

Lee `docs/API.md` (rutas, JSON y errores). Resumen del flujo:

1. **Login**: `GET /auth/me` con las credenciales → devuelve usuario y rol (o 401).
2. **Subir CSV**: `POST /trabajos/importar` (`multipart/form-data`: `nombre` + `fichero`).
3. **Procesar**: `POST /trabajos/{id}/procesar` (solo admin).
4. **Progreso**: `GET /trabajos/{id}/progreso` cada pocos segundos mientras esté `PROCESANDO`.
5. **Leer resultados**: `GET /trabajos/{id}/prompts` y `GET /trabajos/{id}/respuestas`.
6. Mostrar las respuestas como **Markdown** (sanea el HTML resultante; no uses `innerHTML` sin más).
7. Gestionar los errores: 401, 403, 404, 409 y 400 (ver `docs/API.md`).

## 6. Límites y coste (léelo)

- **Cada pregunta procesada cuesta dinero** de la clave del curso. No hagas bucles ni
  procesos automáticos en cada recarga de página.
- El CSV acepta como máximo **20 preguntas** (más → error 400 `CSV INVALIDO`).
- Para probar flujos sin gastar, **usa los trabajos de ejemplo** y evita pulsar *Procesar*
  repetidamente. Un trabajo solo se puede procesar una vez (después responde 409).
- OpenAI se llama a ritmo de una petición por segundo aproximadamente: 20 preguntas
  tardan algo más de 20 s.
- **No publiques tu `.env`** ni la clave en GitHub, capturas, chats o en el código del frontend.
  El navegador nunca debe llevar la clave de OpenAI: solo habla con la API local.

## 7. Comandos útiles

```bash
docker compose ps                  # estado
docker compose logs -f api         # ver qué hace la API
docker compose stop                # parar (se conservan los datos)
docker compose up -d               # volver a arrancar
docker compose down -v             # BORRA todo (también la base) y vuelve a los datos de ejemplo
docker compose pull                # actualizar imágenes (si el profesor avisa)
```

### Probar con curl (PowerShell: usa `curl.exe`, no `curl`)

```powershell
# Quién soy
curl.exe -u admin:admin http://localhost:8080/auth/me

# Subir un CSV (crea el trabajo en estado PENDIENTE)
curl.exe -u admin:admin -F "nombre=Mi primera prueba" -F "fichero=@datos/ejemplo_3_preguntas.csv" http://localhost:8080/trabajos/importar

# Listar trabajos
curl.exe -u user:user http://localhost:8080/trabajos

# Procesar el trabajo 5, el que acabas de subir si es el primero (ojo: llama a OpenAI)
curl.exe -X POST -u admin:admin http://localhost:8080/trabajos/5/procesar

# Progreso y respuestas
curl.exe -u user:user http://localhost:8080/trabajos/5/progreso
curl.exe -u user:user http://localhost:8080/trabajos/5/respuestas
```

También tienes una colección de **Postman** en `postman/` (impórtala en Postman o Bruno).

## 8. Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `Falta OPENAI_API_KEY` al hacer `up` | No existe `.env` o está vacío. Cópialo desde `.env.example`. |
| `port is already allocated` / `address already in use` | Otro programa usa el 8080 o el 5433. Pon `API_PORT=8081` (o `DB_PORT=5434`) en `.env` y repite `up -d`. |
| El navegador dice *CORS* / *blocked by CORS policy* | Tu frontend corre en un puerto no permitido. Usa 5173, 3000, 4200, 4173 u 8081, o pide ampliar la lista. |
| 401 en todas las peticiones | Usuario/contraseña mal. `admin/admin` o `user/user`. |
| 403 al importar o procesar | Estás con `user`. Esas dos acciones requieren `admin`. |
| 409 al procesar | El trabajo ya no está `PENDIENTE` (ya se procesó o está en curso). |
| Prompts en `ERROR` con `OpenAI HTTP 401` | Clave de OpenAI incorrecta o revocada: revisa `.env` y haz `docker compose up -d` otra vez. |
| Prompts en `ERROR` con `OpenAI HTTP 429` | Límite de OpenAI. Espera un minuto y vuelve a intentarlo con otro CSV. |
| Cambio `.env` y no se nota | `docker compose up -d` recrea el contenedor con las nuevas variables. |
| Quiero empezar de cero | `docker compose down -v` y `docker compose up -d`. |
