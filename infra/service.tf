resource "aws_ecs_cluster" "main" {
  name = "${var.project_name}-cluster"
}

locals {
  # Non-secret runtime env. Secrets (DATABASE_URL, AUTH_SECRET) are injected via
  # `secret` blocks from SSM. NOTE: AWS_PROFILE is deliberately NOT set so boto3
  # falls back to the task role for Bedrock (no SSO in prod).
  app_env = {
    AWS_REGION             = var.region
    BEDROCK_MODEL_ID       = var.bedrock_model_id
    BEDROCK_EMBED_REGION   = var.bedrock_embed_region
    BEDROCK_EMBED_MODEL_ID = var.bedrock_embed_model_id
    APP_TIMEZONE           = var.app_timezone
    FRONTEND_ORIGIN        = var.frontend_origin
    PUBLIC_BASE_URL        = var.frontend_origin
    COOKIE_SECURE          = "true" # behind the Express ALB's HTTPS
    SCHEDULER_ENABLED      = "true"
  }
}

# ECS Express Mode: give it an image + 3 roles and it auto-provisions the Fargate
# service, ALB (HTTPS + ACM cert), target groups, security groups, autoscaling,
# CloudWatch, and a public *.ecs.<region>.on.aws URL. No VPC/ALB to manage.
# network_configuration is omitted on purpose → Express uses the account default VPC.
resource "aws_ecs_express_gateway_service" "backend" {
  service_name            = "${var.project_name}-backend"
  cluster                 = aws_ecs_cluster.main.name
  execution_role_arn      = aws_iam_role.execution.arn
  infrastructure_role_arn = aws_iam_role.infrastructure.arn
  task_role_arn           = aws_iam_role.task.arn
  cpu                     = var.task_cpu
  memory                  = var.task_memory
  health_check_path       = var.health_check_path

  primary_container {
    image          = "${aws_ecr_repository.backend.repository_url}:bootstrap"
    container_port = var.container_port

    dynamic "environment" {
      for_each = local.app_env
      content {
        name  = environment.key
        value = environment.value
      }
    }

    secret {
      name       = "DATABASE_URL"
      value_from = aws_ssm_parameter.database_url.arn
    }
    secret {
      name       = "AUTH_SECRET"
      value_from = aws_ssm_parameter.auth_secret.arn
    }
  }

  # Pin to exactly one task: the in-process APScheduler (brief/rollup/utilization
  # jobs) must not run on two instances at once. Revisit if you split the
  # scheduler into its own worker.
  scaling_target = [{
    auto_scaling_metric       = "AVERAGE_CPU"
    auto_scaling_target_value = 80
    min_task_count            = 1
    max_task_count            = 1
  }]

  # The CodePipeline build owns the image tag (commit SHA) after the first deploy;
  # don't let `terraform apply` revert it to :bootstrap.
  lifecycle {
    ignore_changes = [primary_container[0].image]
  }

  depends_on = [
    aws_iam_role_policy_attachment.execution_managed,
    aws_iam_role_policy.execution_secrets,
    aws_iam_role_policy_attachment.infrastructure_managed,
  ]

  tags = { Name = "${var.project_name}-backend" }
}
