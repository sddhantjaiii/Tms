output "backend_url" {
  description = "Public HTTPS URL of the backend. Set this as BACKEND_URL on Vercel."
  value       = try("https://${aws_ecs_express_gateway_service.backend.ingress_paths[0].endpoint}", "(available after first successful deploy)")
}

output "backend_ingress_paths" {
  description = "Raw ingress paths exported by the Express service."
  value       = aws_ecs_express_gateway_service.backend.ingress_paths
}

output "ecr_repository_url" {
  description = "ECR repo the pipeline pushes to (and the bootstrap image goes to)."
  value       = aws_ecr_repository.backend.repository_url
}

output "service_arn" {
  description = "ECS Express service ARN (used by the pipeline to deploy)."
  value       = aws_ecs_express_gateway_service.backend.service_arn
}

output "github_connection_arn" {
  description = "AUTHORIZE THIS in the console: Developer Tools → Connections → set status to Available."
  value       = aws_codestarconnections_connection.github.arn
}

output "codepipeline_name" {
  description = "Backend deploy pipeline."
  value       = aws_codepipeline.backend.name
}

output "next_steps" {
  description = "What to do after apply."
  value = join("\n", [
    "1. Authorize the GitHub connection: console → Developer Tools → Connections → '${aws_codestarconnections_connection.github.name}' → Update pending connection.",
    "2. Set Vercel env BACKEND_URL to the backend_url output above.",
    "3. Push to '${var.github_branch}' to trigger the first pipeline build + deploy.",
  ])
}
