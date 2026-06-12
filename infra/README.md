# Infra (Terraform) — DEFINIDA, no desplegada

> **Alcance:** esta infraestructura está **definida**, no aplicada en una cuenta AWS real.
> El challenge pide la *definición* de infra, no el deploy. Por eso `providers.tf` trae los
> `skip_*` que permiten `init/validate/plan` sin credenciales. Un deploy real quita esos skips
> y corre con un IAM role/SSO; nada de credenciales en el repo.

Refleja el target descrito en [`../docs/architecture.md`](../docs/architecture.md) y justificado
en [`../docs/decisions.md`](../docs/decisions.md): **ECS Fargate** (gateway público + ai-service
interno) detrás de **ALBs**, **RDS PostgreSQL** gestionado y **Secrets Manager** inyectado por
IAM con privilegio mínimo.

## Módulos

| Módulo | Responsabilidad |
|---|---|
| `vpc` | VPC, subnets públicas/privadas, IGW, NAT, route tables |
| `security` | Security groups con privilegio mínimo (internet → ALB → gateway → ALB interno → ai-service; y → RDS) |
| `alb` | ALB reutilizable (internet-facing para gateway, interno para ai-service) |
| `rds` | PostgreSQL gestionado, privado, cifrado; password generado |
| `secrets` | Secrets Manager (ANTHROPIC, GEMINI, PINECONE, JWT_SECRET, DATABASE_URL) |
| `ecs` | Cluster Fargate, IAM (execution/task roles), task definitions y services |

## Secretos (no plaintext)

- Las API keys se pasan por `terraform.tfvars` (gitignored) o `TF_VAR_*`; **nunca** se commitean.
- `JWT_SECRET` y el password de RDS los **genera Terraform** (`random_password`); no existen como input.
- `DATABASE_URL` se compone con el endpoint de RDS + el password generado y se guarda en Secrets Manager.
- ECS inyecta los secretos como env vars en runtime vía el *execution role* (lectura acotada a los ARNs de esta app). En ningún punto (repo, imagen, logs) el valor aparece en plano. Rotación: ver [`../docs/runbook.md`](../docs/runbook.md).

## Validar (sin desplegar)

```bash
cp terraform.tfvars.example terraform.tfvars   # opcional; los defaults alcanzan para validar
terraform init
terraform validate
terraform plan      # plan de creación; NO se hace apply
```

## Pendiente para un deploy real (fuera de alcance)

- Backend remoto de estado (S3 + DynamoDB lock) en vez del state local.
- HTTPS en el ALB público (ACM + listener 443) y un dominio.
- Migraciones (`alembic upgrade head`) como one-off ECS task tras el primer deploy.
- `multi_az`, backups y `deletion_protection` en RDS para producción.
