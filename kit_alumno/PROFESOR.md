# Guía del profesor (no se reparte a los alumnos)

Esta carpeta es la plantilla que se entrega. Cada alumno ejecuta **su propia copia** de la API
y de PostgreSQL en su ordenador, con una clave de OpenAI del curso.

## 1. Qué hay que preparar

1. **Imagen de la API** publicada o distribuida (sección 2).
2. **Clave de OpenAI del curso**, aislada y con límite de gasto (sección 3).
3. Repositorio plantilla con el contenido de `kit_alumno/` (sin `PROFESOR.md`).

## 2. Distribuir la imagen

Desde la raíz del proyecto (`procesamientoia_py`, donde está el `Dockerfile`):

```bash
docker build -t procesamientoia-api:kit .
```

### Opción A · Registro (GitHub Container Registry)

```bash
docker tag procesamientoia-api:kit ghcr.io/<ORGANIZACION>/procesamientoia-api:1
echo <TOKEN_CON_write:packages> | docker login ghcr.io -u <USUARIO> --password-stdin
docker push ghcr.io/<ORGANIZACION>/procesamientoia-api:1
```

Haz el paquete **público** (Package settings → Change visibility) para que los alumnos no necesiten
iniciar sesión, y en el `.env` de la plantilla (o en las instrucciones) pon:

```
API_IMAGE=ghcr.io/<ORGANIZACION>/procesamientoia-api:1
```

La imagen **no contiene claves**: la clave de OpenAI se inyecta al arrancar desde el `.env` de cada alumno.

### Opción B · Sin Internet en el aula (fichero)

```bash
docker save procesamientoia-api:kit -o procesamientoia-api.tar     # en tu equipo
docker load -i procesamientoia-api.tar                             # en el de cada alumno
```

Reparte el `.tar` por USB o red del centro. Los alumnos aún necesitan la imagen
`postgres:18` (se descarga la primera vez; si no hay Internet, expórtala igual con `docker save postgres:18`).

## 3. Clave de OpenAI: control del gasto

**Nunca repartas tu clave personal ni la de producción.** Una clave en claro compartida con un grupo
acaba en capturas, repositorios y chats. Recomendado:

1. En el panel de OpenAI crea un **proyecto dedicado** al curso y una **clave de ese proyecto**.
2. Fija en el proyecto un **límite de gasto mensual** bajo y, si el panel lo ofrece, limita los modelos
   permitidos al que uses en clase. *(Las opciones exactas cambian: compruébalas en el panel de OpenAI.)*
3. Entrega la clave por un canal privado, no por un documento compartido que quede archivado.
4. Al terminar el curso o ante cualquier sospecha de fuga, **revoca la clave** (los alumnos solo tendrán
   que pedir otra; no hay nada más que cambiar).
5. Si prefieres una clave por alumno, usa la misma técnica con claves separadas por alumno o grupo en
   ese proyecto: así sabes quién gasta y puedes revocar una sola.

> Aviso: el documento `Reto_Merkle_Tareas_ADT_PSP.docx` incluye una clave en claro. Revócala y no reutilices
> esa clave en el curso.

### Palancas de coste (variables del `docker-compose.yml`)

| Variable | Efecto | Valor del kit |
|---|---|---|
| `OPENAI_MODEL` | Modelo usado. Pon uno económico para clase | `gpt-5.5` (cámbialo en `.env`) |
| `OPENAI_INTERVALO_MS` | Pausa entre peticiones; más alto = menos gasto por minuto | `1000` |
| `MAX_PREGUNTAS_CSV` | Máximo de preguntas por CSV | `20` |
| `PROCESAMIENTO_NUMERO_TAREAS` | Tareas concurrentes (siguen compartiendo el limitador) | `2` |

Para fijar un modelo y un límite para todo el grupo sin tocar el compose, añade esas variables al `.env`
de la plantilla (`OPENAI_MODEL`, `OPENAI_INTERVALO_MS`, `MAX_PREGUNTAS_CSV` ya se leen desde ahí).
Estimación del peor caso por alumno: `MAX_PREGUNTAS_CSV` × nº de trabajos que procese × coste por pregunta;
el límite mensual del proyecto es la protección real.

## 4. Qué ven los alumnos y qué NO

- Usuarios fijos `admin/admin` y `user/user`, PostgreSQL `alumno/alumno`: solo escuchan en `127.0.0.1`
  (no son accesibles desde la red del aula). No uses este compose en un servidor compartido.
- `/docs` (Swagger) está activo para facilitar el trabajo; en producción está desactivado.
- Los datos viven en el volumen `pg_data` de cada alumno; `docker compose down -v` los reinicia.

## 5. Actualizar la imagen durante el curso

1. Reconstruye y publica con otra etiqueta (`:2`) o reparte un nuevo `.tar`.
2. Los alumnos cambian `API_IMAGE` en su `.env` y ejecutan `docker compose pull api && docker compose up -d`
   (o `docker load` + `docker compose up -d`). Los datos no se pierden.
3. Si el cambio altera la base de datos, la API aplica las migraciones sola al arrancar (Alembic).

## 6. Comprobaciones antes de la primera clase

- [ ] `docker compose --env-file .env.example config -q` sin errores.
- [ ] Un equipo limpio hace `docker compose up -d`, abre `/docs` y ve los 4 trabajos de ejemplo.
- [ ] Un CSV de 21 preguntas (`datos/demasiadas_21_preguntas.csv`) responde 400.
- [ ] Un CSV de 3 preguntas (`datos/ejemplo_3_preguntas.csv`) se procesa con la clave del curso y
      el gasto aparece en el panel del proyecto de OpenAI.
- [ ] Los alumnos con Windows tienen Docker Desktop con WSL 2 funcionando.
- [ ] Los puertos 8080 y 5433 están libres (o se cambian con `API_PORT`/`DB_PORT`).
