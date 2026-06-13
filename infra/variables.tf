variable "project_name" {
  description = "Name prefix for all resources."
  type        = string
  default     = "pulse"
}

variable "region" {
  description = "AWS region for the backend + pipeline. Co-located with Neon + Claude Bedrock."
  type        = string
  default     = "ap-southeast-1"
}

# ---- container / runtime ----

variable "container_port" {
  description = "Port the FastAPI container listens on (uvicorn)."
  type        = number
  default     = 8000
}

variable "task_cpu" {
  description = "Fargate task CPU units (256-4096, powers of 2)."
  type        = string
  default     = "1024"
}

variable "task_memory" {
  description = "Fargate task memory in MiB (512-8192)."
  type        = string
  default     = "2048"
}

variable "health_check_path" {
  description = "HTTP path the ALB health check hits."
  type        = string
  default     = "/api/health"
}

# ---- app config (non-secret env) ----

variable "frontend_origin" {
  description = "The Vercel URL of the frontend. Used for CORS (FRONTEND_ORIGIN) + OAuth redirect base (PUBLIC_BASE_URL). e.g. https://pulse.vercel.app"
  type        = string
}

variable "bedrock_model_id" {
  description = "Claude model / inference profile id (in var.region)."
  type        = string
  default     = "global.anthropic.claude-sonnet-4-5-20250929-v1:0"
}

variable "bedrock_embed_region" {
  description = "Region for Titan embeddings (not available in ap-southeast-1)."
  type        = string
  default     = "ap-south-1"
}

variable "bedrock_embed_model_id" {
  description = "Titan embeddings model id."
  type        = string
  default     = "amazon.titan-embed-text-v2:0"
}

variable "app_timezone" {
  description = "APScheduler timezone for brief/rollup/utilization jobs."
  type        = string
  default     = "Asia/Kolkata"
}

# ---- secrets (kept out of state where possible; stored as SSM SecureString) ----

variable "database_url" {
  description = "Neon Postgres connection string (postgresql://...). Stored as an SSM SecureString."
  type        = string
  sensitive   = true
}

variable "auth_secret" {
  description = "JWT/session signing secret (>=32 bytes). Stored as an SSM SecureString."
  type        = string
  sensitive   = true
}

# ---- pipeline source ----

variable "github_owner" {
  description = "GitHub org/user that owns the repo (CodePipeline source)."
  type        = string
}

variable "github_repo" {
  description = "GitHub repository name (the Pulse monorepo)."
  type        = string
}

variable "github_branch" {
  description = "Branch CodePipeline tracks for backend deploys."
  type        = string
  default     = "main"
}
