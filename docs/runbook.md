# Runbook

Guía operativa: cómo correr el proyecto, variables de entorno, manejo de secrets y deploy. El target de infraestructura y su justificación están en [`architecture.md`](architecture.md) y [`decisions.md`](decisions.md).

---

## Setup local

Requisitos: Docker + Docker Compose.

```bash
# 1. Copiar y completar las variables de entorno
cp .env.example .env

# 2. Levantar gateway + ai-service + Postgres
docker-compose up --build
```

- Gateway (API pública): `http://localhost:8080`
- AI service (interno): `http://localhost:8000`
- PostgreSQL: `localhost:5432`

Para correr **sin ninguna API key** (útil para evaluar): `LLM_PROVIDER=mock`.

### Migraciones (local vs producción)

- **Local**: el `command` del `ai-service` en `docker-compose.yml` corre `alembic upgrade head` y luego `uvicorn`. Como el servicio depende de Postgres con `condition: service_healthy`, las migraciones se aplican recién cuando la DB está lista. No hay paso manual: `docker-compose up` deja el esquema creado.
- **Producción**: la imagen Docker arranca **solo `uvicorn`** (el `CMD` del Dockerfile, sin migraciones). Las migraciones se ejecutan como un **one-off task** controlado (p. ej. un ECS Run-Task / job de deploy con `alembic upgrade head`), no en el arranque de cada réplica — así N contenedores escalando en paralelo no compiten por migrar la misma base.

El frontend se levanta desde su propio repo (ver su README), apuntando `VITE_API_URL` al gateway.

---

## Variables de entorno

**ai-service (Python)**

| Variable | Descripción |
|---|---|
| `LLM_PROVIDER` | `claude` \| `gemini` \| `mock` |
| `ANTHROPIC_API_KEY` | Key de Claude (si `LLM_PROVIDER=claude`) |
| `GEMINI_API_KEY` | Key de Gemini (si `LLM_PROVIDER=gemini`) |
| `PINECONE_API_KEY` | Key de Pinecone |
| `PINECONE_INDEX` | Nombre del índice de vectores |
| `DATABASE_URL` | Cadena de conexión a Postgres |

**gateway (Node)**

| Variable | Descripción |
|---|---|
| `JWT_SECRET` | Secreto para firmar/verificar JWT |
| `AI_SERVICE_URL` | URL interna del ai-service (proxy) |
| `PORT` | Puerto del gateway (default 8080) |

`.env.example` lista todas las variables con valores de ejemplo (nunca reales). `.env` está en `.gitignore` y no se commitea.

---

## Dónde viven las API keys

- **Local**: en el archivo `.env`, que está en `.gitignore` y nunca se sube al repo. `.env.example` solo contiene placeholders.
- **Producción**: en **AWS Secrets Manager**, cifradas. Los contenedores ECS las reciben en runtime a través del IAM task role (con permiso de lectura solo sobre los secrets que necesitan). **Nunca** están en la imagen Docker, en el código, ni en el repositorio.

Este es el requisito de *"no plaintext keys"* del challenge: en ningún punto del ciclo (repo, imagen, logs) la key aparece en texto plano.

---

## Cómo se rotan las keys

- **AWS Secrets Manager** soporta rotación automática programada (vía una Lambda de rotación) o rotación manual.
- El proceso: se actualiza el valor del secret en Secrets Manager; los servicios toman el nuevo valor en el siguiente arranque (deploy rolling) o mediante refresh del secret.
- La **abstracción de providers** ayuda: como el código depende de la interfaz y no de una key hardcodeada, rotar una credencial no requiere cambios de código ni downtime más allá del rolling restart.

---

## Separación config vs code

- Toda la configuración vive **fuera del código**: secretos en Secrets Manager, parámetros no sensibles en variables de entorno / SSM Parameter Store.
- El mismo artefacto (imagen Docker) corre en cualquier ambiente cambiando solo la config; el código no cambia entre dev / staging / prod.

---

## Deploy

**Local** — `docker-compose up` (descrito arriba).

**AWS** — la infraestructura está **definida en Terraform** bajo `infra/` (ECS Fargate, RDS Postgres, Secrets Manager, ALB). Flujo estándar:

```bash
cd infra
terraform init
terraform plan
terraform apply
```

> Nota de alcance: la infra está **definida pero no desplegada** en una cuenta AWS real en esta entrega. El challenge pide la *definición* de infraestructura, no el deploy aplicado. El target (Fargate vs EKS vs Lambda) y su justificación están en [`decisions.md`](decisions.md); el comportamiento de scaling bajo carga, en [`architecture.md`](architecture.md).
