terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source = "hashicorp/aws"
      # aws_ecs_express_gateway_service landed in 6.49.0 (Jun 2026).
      version = ">= 6.49.0"
    }
  }

  # Remote state is recommended once more than one person runs this.
  # Uncomment and create the bucket + DynamoDB lock table first.
  # backend "s3" {
  #   bucket         = "pulse-tfstate-<account-id>"
  #   key            = "pulse/infra.tfstate"
  #   region         = "ap-southeast-1"
  #   dynamodb_table = "pulse-tflock"
  #   encrypt        = true
  # }
}
