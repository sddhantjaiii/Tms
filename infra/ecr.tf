resource "aws_ecr_repository" "backend" {
  name = "${var.project_name}-backend"
  # MUTABLE so the one-time :bootstrap push (and re-pushes during setup) are easy;
  # the pipeline tags every real build with the immutable commit SHA anyway.
  image_tag_mutability = "MUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

# Keep the registry small: expire all but the 10 most recent images.
resource "aws_ecr_lifecycle_policy" "backend" {
  repository = aws_ecr_repository.backend.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep last 10 images"
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = 10
      }
      action = { type = "expire" }
    }]
  })
}
