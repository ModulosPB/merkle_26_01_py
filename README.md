# Procesamiento masivo de consultas a IA — versión Python + PostgreSQL

Réplica de la aplicación Java/Spring Boot (`procesamientoia`) con **FastAPI**,
**SQLAlchemy 2 (asyncio)** y **PostgreSQL**, preparada para ejecutarse en
**varios procesos** (varios workers de uvicorn y/o varios contenedores).

El contrato REST es el mismo que el de la versión Java, de modo que el cliente
web actual debería funcionar sin cambios.

## Requisitos

| Componente | Versión |
|---|---|
| Python | 3.13 (imagen: `3.13.4`, ver `PYTHON_VERSION`) |
| PostgreSQL | 18 (imagen oficial `postgres:18`) |
| Docker + Docker Compose | para el despliegue |

## API

| Método | Ruta | Rol | Respuesta |
|---|---|---|---|
| GET | `/auth/me` | autenticado | 200 `{username, roles}` |
| POST | `/trabajos/importar` | ADMIN | 201 `Trabajo` (multipart: `nombre`, `fichero`) |
| POST | `/trabajos/{id}/procesar` | ADMIN | 200 texto plano · 409 si no está `PENDIENTE` |
| GET | `/trabajos` | USER, ADMIN | 200 `[Trabajo]` |
| GET | `/trabajos/{id}` | USER, ADMIN | 200 `Trabajo` |
| GET | `/trabajos/{id}/prompts` | USER, ADMIN | 200 `[Prompt]` |
| GET | `/trabajos/{id}/respuestas` | USER, ADMIN | 200 `[Respuesta]` (con `promptId`) |
| GET | `/trabajos/{id}/progreso` | USER, ADMIN | 200 `{total, pendientes, procesando, completados, errores}` |

HTTP Basic + BCrypt. Sin credenciales → 401; sin rol suficiente → 403. Todos los
errores tienen el formato `{fecha, estado, error, mensaje, ruta}`.
El CSV debe ser UTF-8, con la cabecera `pregunta` y una pregunta por línea.

## Cómo funciona con varios procesos

En Java la corrección dependía de `synchronized` (válido solo dentro de una JVM).
Aquí **ningún estado compartido vive en memoria**; lo decide PostgreSQL:

| Problema | Solución |
|---|---|
| Dos procesadores no deben coger el mismo prompt | `UPDATE … WHERE id = (SELECT … FOR UPDATE SKIP LOCKED LIMIT 1)` |
| Respetar el límite de OpenAI entre *todos* los procesos | Limitador compartido: fila `rate_limiter`, reserva atómica de huecos con el reloj de la BD |
| Un trabajo solo puede arrancarse una vez | `UPDATE trabajo SET estado='PROCESANDO' WHERE estado='PENDIENTE'` (el perdedor recibe 409) |
| Cerrar el trabajo cuando acaba el último prompt | Se hace en una transacción posterior al commit del prompt: nunca se queda sin cerrar |
| Un proceso cae con prompts en curso | `lease` (`PROMPT_LEASE_SEGUNDOS`): pasado ese tiempo el prompt vuelve a poder reclamarse |
| Un proceso cae y deja un trabajo a medias | Cada proceso vigila: si un trabajo `PROCESANDO` lleva `ADOPCION_INACTIVIDAD_SEGUNDOS` sin actividad y tiene trabajo pendiente, lo adopta |
| Parada ordenada (`docker stop`) | Los prompts en curso se devuelven a `PENDIENTE` |
| Arranque simultáneo de varios procesos | Migraciones con `pg_advisory_lock`; usuarios iniciales con `ON CONFLICT DO NOTHING` |

Garantía: **al menos una vez**. Si un proceso muere justo tras enviar un prompt
a OpenAI y antes de guardar la respuesta, ese prompt puede enviarse de nuevo; nunca se
pierde ni se guarda dos veces (`respuesta.prompt_id` es único).

Los reintentos son los de la versión Java: solo ante un 429, con espera 2 s → 4 s → 8 s
(`OPENAI_ESPERA_REINTENTO_MS`, `OPENAI_MAX_REINTENTOS`), y pasando por el limitador
antes de cada intento.

## Despliegue con Docker

```bash
cp .env.example .env      # (en Windows: copy .env.example .env) y rellenarlo
docker compose up -d --build
```

Variables de `.env`:

| Variable | Obligatoria | Descripción |
|---|---|---|
| `API_HOST` | sí | Dominio público; Caddy le pide el certificado HTTPS |
| `DB_PASSWORD` | sí | Contraseña del usuario `alumno` de PostgreSQL |
| `OPENAI_API_KEY` | sí | Clave de OpenAI (nunca en el código ni en Git) |
| `ADMIN_PASSWORD`, `USER_PASSWORD` | sí | Contraseñas iniciales de `admin` y `user` (se guardan con BCrypt) |
| `PYTHON_VERSION` | no (`3.13.4`) | Versión de Python de la imagen (argumento de construcción) |
| `OPENAI_MODEL` | no (`gpt-5.5`) | Modelo de la Responses API |
| `OPENAI_INTERVALO_MS` | no (`1000`) | Separación mínima entre envíos a OpenAI, global a todos los procesos |
| `WEB_CONCURRENCY` | no (`2`) | Procesos uvicorn por contenedor |
| `PROCESAMIENTO_NUMERO_TAREAS` | no (`4`) | Tareas simultáneas por trabajo y proceso |
| `CORS_ALLOWED_ORIGINS` | no | Orígenes del cliente web, separados por comas |

Servicios:

* `postgres`: PostgreSQL 18; puerto 5432 solo en `127.0.0.1`.
* `api`: ejecuta `alembic upgrade head` y arranca `WEB_CONCURRENCY` procesos uvicorn.
  Sin puertos publicados.
* `caddy`: HTTPS automático hacia `api:8000`.

Para más capacidad: `docker compose up -d --scale api=3` (Caddy reparte por DNS) o
sube `WEB_CONCURRENCY`. Todo sigue coordinado por la base de datos.

### Notas sobre PostgreSQL 18

* **Volumen:** desde la 18 la imagen oficial guarda los datos en
  `/var/lib/postgresql/18/docker` y el volumen se monta en **`/var/lib/postgresql`**
  (no en `/var/lib/postgresql/data`, como hasta la 17). Montarlo en la ruta antigua hace
  que el contenedor falle o que los datos no se guarden en el volumen.
* **Actualizar desde otra versión mayor:** un volumen creado con PostgreSQL 17 (o
  anterior) no sirve para la 18; hay que migrarlo con `pg_upgrade` o con
  `pg_dump`/`pg_restore`.

### Cambiar la versión de Python

`PYTHON_VERSION` se pasa como argumento de construcción desde `docker-compose.yml`
al `Dockerfile`. Para cambiarla, ponla en `.env` y reconstruye:

```bash
docker compose up -d --build
```

## Desarrollo y pruebas

Entorno virtual (Python 3.13):

```powershell
# Windows (PowerShell)
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1      # si lo bloquea: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

```bash
# Linux / macOS / WSL
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

Las pruebas necesitan un PostgreSQL **vacío y desechable** (¡VACÍAN las tablas! nunca
las apuntes a una base de datos con datos). Una forma rápida es el propio compose:

```bash
docker compose up -d postgres
export TEST_DATABASE_URL=postgresql+psycopg://alumno:<DB_PASSWORD>@127.0.0.1:5432/procesamientoia
pytest                       # todas
pytest -m "not multiproceso" # solo las rápidas, en un único proceso
```

* `tests/test_api.py`: contrato REST, seguridad, errores, reintentos.
* `tests/test_multiproceso.py`: procesos uvicorn reales (reclamación sin duplicados,
  limitador compartido, arranque simultáneo, caída con `kill -9` y adopción).
* `tests/fake_openai.py`: OpenAI simulado (429, 401, respuesta vacía…).

Las pruebas multiproceso usan los puertos 8101, 8102 y 9101.

### Windows nativo

Pensado para ejecutarse en Linux (Docker o WSL). En Windows nativo hay dos limitaciones
conocidas, **no probadas**:

* `psycopg` en modo asíncrono no funciona con el bucle de eventos por defecto de Windows
  (`ProactorEventLoop`); haría falta `SelectorEventLoop`.
* `tests/test_multiproceso.py` usa `os.killpg`, que Windows no tiene.

En Windows, usa el entorno virtual para el editor y las dependencias, y ejecuta la
aplicación y las pruebas con Docker o WSL.

## Entorno para alumnos (`kit_alumno/`)

La carpeta `kit_alumno/` es una plantilla para que los alumnos programen **el frontend** contra esta API
en su propio ordenador (cada uno con su clave de OpenAI del curso). Contiene un `docker-compose.yml`
propio, README para el alumno, referencia de la API, colección Postman, CSV de prueba y `PROFESOR.md`
(cómo distribuir la imagen y limitar el gasto). Se reparte sin `PROFESOR.md`.

Para ello la API tiene tres ajustes **opcionales** (por defecto no cambian nada):

| Variable | Defecto | Efecto |
|---|---|---|
| `MAX_PREGUNTAS_CSV` | `0` | Máximo de preguntas por CSV importado (0 = sin límite); más → 400 `CSV INVALIDO` |
| `CARGAR_DATOS_DEMO` | `false` | Si no hay ningún trabajo, crea 4 de ejemplo (finalizado, con errores, en curso, pendiente); no llaman a OpenAI |
| `ADOPCION_ACTIVA` | `true` | Desactiva la vigilancia de trabajos huérfanos. Con ella desactivada y datos demo, se crea además un trabajo `PROCESANDO` estático |

Con `HABILITAR_DOCS=true`, Swagger (`/docs`) muestra el botón **Authorize** (HTTP Basic).

## Estado de la verificación

* **Probado (Linux, Python 3.13, PostgreSQL 16):** 43 pruebas, incluidas las de procesos
  reales; arranque completo con `docker-entrypoint.sh` y 3 procesos sobre una base vacía.
* **No probado todavía:** construcción de la imagen Docker, `docker compose up` completo,
  PostgreSQL 18, Python 3.13.4 exacto, Windows nativo y el cliente web real.

## Diferencias con la versión Java

* `Prompt.mensajeError` es `null` hasta que hay un error (en Oracle `''` se guardaba como `NULL`).
* Se validan `nombre` (≤ 100) y cada pregunta (≤ 2000): 400 en vez de un 500.
* El CSV se importa en una sola transacción; uno inválido no deja nada guardado.
* `/respuestas` se ordena por `promptId`.
* `fechaCreacion` es hora local del servidor, sin zona, igual que `LocalDateTime`
  (en Docker, UTC salvo que se defina `TZ`).
* Los hashes BCrypt de `USUARIOS` son compatibles: se pueden copiar tal cual.
* `/docs` (Swagger) está desactivado; se activa con `HABILITAR_DOCS=true`.
