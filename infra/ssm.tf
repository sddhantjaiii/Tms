# Secrets live as SSM SecureString parameters (free tier, cheaper than Secrets
# Manager) and are injected into the container at runtime via the task's
# `secrets` references — never baked into the image or printed in env.
resource "aws_ssm_parameter" "database_url" {
  name        = "/${var.project_name}/DATABASE_URL"
  description = "Neon Postgres connection string for the Pulse backend"
  type        = "SecureString"
  value       = var.database_url

  lifecycle {
    # Rotate the secret in SSM directly without Terraform reverting it.
    ignore_changes = [value]
  }
}

resource "aws_ssm_parameter" "auth_secret" {
  name        = "/${var.project_name}/AUTH_SECRET"
  description = "JWT/session signing secret for the Pulse backend"
  type        = "SecureString"
  value       = var.auth_secret

  lifecycle {
    ignore_changes = [value]
  }
}
