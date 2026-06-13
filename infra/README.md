# Pulse — Infrastructure (AWS, minimum setup)

Terraform/OpenTofu IaC for the Pulse backend on AWS. Frontend deploys to **Vercel**, database stays on **Neon** — neither is managed here.

## Architecture

```
GitHub (monorepo) ──▶ CodePipeline ──▶ CodeBuild ── docker build backend
   │                                       │            push image → ECR
   └─ frontend/ ─▶ Vercel                  └──────────── deploy → ECS Express
                                                              │
ECS Express Mode service (Fargate, pinned to 1 task)         │ auto-creates:
   ├─ ALB (HTTPS + ACM cert) + target groups + security groups + autoscaling
   ├─ CloudWatch logs/metrics + a public  *.ecs.<region>.on.aws  URL
   ├──▶ Neon Postgres        (TLS, public internet)        [ap-southeast-1]
   ├──▶ Claude  Bedrock      (via the task IAM role)        [ap-southeast-1]
   └──▶ Titan   embeddings   (via the task IAM role)        [ap-south-1, cross-region]

Secrets (DATABASE_URL, AUTH_SECRET) → SSM Parameter Store (SecureString), injected at runtime.
```

**Why ECS Express Mode and not App Runner?** App Runner entered maintenance mode and stopped accepting new customers on **2026-04-30**. ECS Express Mode is AWS's official successor — same "just give it a container" simplicity (it auto-provisions the ALB/HTTPS/autoscaling/CloudWatch), built on Fargate, current, and Terraform-supported (`aws_ecs_express_gateway_service`, provider ≥ 6.49).

**Why pinned to 1 task?** The backend runs an in-process APScheduler (morning/evening briefs, rollups, nightly utilization). `scaling_target { min=max=1 }` guarantees those jobs never run on two instances at once. If you later need to scale out, split the scheduler into its own worker first.

## Files

| File | Purpose |
|---|---|
| `versions.tf` / `providers.tf` | Terraform + AWS provider (region `ap-southeast-1`) |
| `variables.tf` / `terraform.tfvars.example` | Inputs (GitHub repo, frontend URL, secrets) |
| `ecr.tf` | Container registry (keeps last 10 images) |
| `iam.tf` | Execution role, **infrastructure role** (Express ALB/SG provisioning), **task role** (Bedrock) |
| `ssm.tf` | `DATABASE_URL` + `AUTH_SECRET` as SecureString params |
| `service.tf` | ECS cluster + the `aws_ecs_express_gateway_service` |
| `pipeline.tf` | GitHub connection, CodeBuild, CodePipeline + their roles |
| `buildspec.yml` | docker build → push ECR → `update-express-gateway-service` |
| `outputs.tf` | backend URL, ECR repo, connection ARN, next steps |

## Prerequisites

- OpenTofu ≥ 1.6 (or Terraform) and the AWS CLI, authenticated to account `093667081182` (e.g. `aws sso login --profile default`).
- Docker (only for the one-time bootstrap image push below).
- A GitHub repo holding this monorepo.

## Deploy (first time)

```bash
cd infra
cp terraform.tfvars.example terraform.tfvars   # fill in github_*, frontend_origin, database_url, auth_secret
export AWS_PROFILE=default

tofu init

# 1) Create just the ECR repo so we can seed an initial image.
tofu apply -target=aws_ecr_repository.backend

# 2) Bootstrap image (the service needs something to pull on creation; the
#    pipeline replaces it with SHA-tagged images afterwards).
ECR=$(tofu output -raw ecr_repository_url)
aws ecr get-login-password --region ap-southeast-1 | docker login --username AWS --password-stdin "${ECR%/*}"
docker build -t "$ECR:bootstrap" -f ../backend/Dockerfile ../backend
docker push "$ECR:bootstrap"

# 3) Stand up everything else.
tofu apply

# 4) Authorize the GitHub connection (one-time, in the console):
#    Developer Tools → Connections → "pulse-github" → Update pending connection.
tofu output github_connection_arn

# 5) Point Vercel at the backend, then push to main to trigger the pipeline.
tofu output backend_url        # → set as BACKEND_URL in Vercel project settings
```

## Vercel (frontend)

The frontend is server-side rendered and talks to the backend **server-to-server** (a BFF: `src/lib/api.ts` forwards the session cookie). So there is **no cross-site cookie / CORS issue** between the Vercel and ECS domains. Just set, in the Vercel project:

- `BACKEND_URL` = the `backend_url` output (server-only var — do **not** prefix with `NEXT_PUBLIC_`).

## Notes & gotchas

- **Bedrock auth in prod is the task role** — no SSO. `AWS_PROFILE` is intentionally not set on the container so boto3 uses the task role. The task role grants `bedrock:InvokeModel*` on foundation models + inference profiles.
- **Image drift:** Terraform sets the image to `:bootstrap` once, then `lifecycle.ignore_changes` hands ownership of the tag to the pipeline. `tofu apply` won't revert it.
- **Secrets rotation:** edit the SSM params directly (or via `tofu apply` after changing the tfvars — `ignore_changes = [value]` means Terraform won't clobber an out-of-band rotation; remove that line if you want Terraform to be the source of truth).
- **Networking:** `network_configuration` is omitted, so Express uses the account default VPC and manages egress. If you must use a custom/private VPC, add a `network_configuration` block with ≥2 subnets (and a NAT or VPC endpoints for egress to Neon/Bedrock/ECR).
- **Cost (rough, idle):** 1 small Fargate task + the Express-managed ALB + CloudWatch ≈ low tens of USD/month. ECS Express Mode itself adds no charge.
- **Optional notification/Microsoft env** (`SMTP_*`, `TEAMS_WEBHOOK_URL`, `SLACK_WEBHOOK_URL`, `AUTH_MICROSOFT_ENTRA_ID_*`) are unset by default; add them to `local.app_env` (non-secret) or as SSM `secret` blocks (secret) in `service.tf` when you configure them.
```
