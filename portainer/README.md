# FONPESCA — despliegue con Docker / Portainer

Copia de producción. **No** incluye `tests/`, `docs/`, `scripts/`, `memory/`,
`PLAN_DE_TRABAJO.md`, el CSV fuente ni los respaldos: eso vive en la carpeta de
desarrollo.

> Esta carpeta es la vía de **acceso desde otros equipos** (puerto 6559). La
> carpeta hermana `local/` (puerto 8081) queda sólo en la máquina donde se
> ejecuta.

## Qué hay aquí

| Archivo | Qué es |
|---|---|
| `Dockerfile` | Imagen `python:3.12-slim` + código + BD semilla |
| `docker-compose.yml` | Stack: publica **172.17.94.45:6559** → `8081` del contenedor |
| `requirements.txt` | Dependencias fijadas |
| `app/` | Código, plantillas Jinja2 y estáticos |
| `sql/` | Esquema y semillas que usa `init_db()` |
| `parsun.db` | BD semilla: 819 motores, 417 beneficiarios, 260 CONPPA |

No hay servicios externos: la base de datos es SQLite y viaja dentro de la
imagen. `db.init_db()` corre idempotente en cada arranque (esquema, 25 estados
y usuario `admin` si faltan).

## Requisitos

- Docker Engine con plugin **Compose v2** (`docker compose version`).
- Si el stack se levanta en **otro** host, esa máquina necesita el código
  (carpeta copiada o repo git) **o** una imagen publicada — ver Opción B.

---

## Opción A — levantar en el propio host

```powershell
cd <carpeta portainer>
docker compose up -d --build
```

| | |
|---|---|
| Aplicación | http://172.17.94.45:6559 |
| Login | `admin` / `admin12345` |
| Logs | `docker compose logs -f fonpesca` |
| Parar | `docker compose down` (los datos **se conservan**) |
| Salud | `docker inspect -f '{{.State.Health.Status}}' fonpesca` → `healthy` |

## Opción B — imagen publicada + Portainer

Portainer **no compila** una pila que se sube como texto (no tiene el contexto
de build). En ese caso publica la imagen primero:

```powershell
docker build -t <tu-registro>/fonpesca:1.0.0 .
docker push  <tu-registro>/fonpesca:1.0.0
```

Después, en `docker-compose.yml` **borra las 3 líneas de `build:`** y deja sólo
`image: <tu-registro>/fonpesca:1.0.0`. En Portainer: **Stacks → Add stack**,
pega el YAML (o apunta al repositorio git) y despliega.

## Opción C — carpeta copiada al host + Portainer

```powershell
scp -r . usuario@172.17.94.45:/opt/fonpesca
ssh usuario@172.17.94.45 "cd /opt/fonpesca && docker compose up -d --build"
```

Portainer verá el contenedor **fonpesca** en *Containers* sin necesidad de
crear la pila desde la interfaz.

---

## Los datos

- El contenedor lee `/datos/parsun.db` (`env PARSUN_DB`).
- `parsun_datos` es un **volumen con nombre**: en el primer arranque Docker
  copia ahí la `parsun.db` de la imagen; desde entonces **sobrevive** a
  `down`, `pull`, `restart` y redespliegues.

> ⚠️ `docker compose down -v` **borra el volumen y todos los datos reales.**
> Sin `-v` es seguro.

Para cargar una BD distinta, sustituye el archivo y levanta de nuevo sin
volumen previo:

```powershell
docker compose down -v
Copy-Item ..\parsun.db .\parsun.db
docker compose up -d
```

## Cambiar IP o puerto

En `docker-compose.yml`:

```yaml
    ports:
      - "172.17.94.45:6559:8081"   # IP:fuerto_del_host:puerto_del_contenedor
      # - "0.0.0.0:6559:8081"      # alternativa: todas las interfaces
```

Si Docker falla con *address not available*, `172.17.94.45` **no está**
configurada en ese host: usa `0.0.0.0` o la IP correcta. El puerto `6559` debe
estar abierto en el cortafuegos del host Docker.

## Compromisos de la imagen

| | |
|---|---|
| Base | `python:3.12-slim` |
| Usuario | `root` (por defecto de la imagen base) |
| Escucha | `0.0.0.0:8081` dentro del contenedor |
| Sondeo | `HEALTHCHECK` contra `/health` cada 30 s |
| Cachés | `PYTHONDONTWRITEBYTECODE=1`, `pip --no-cache-dir` |
