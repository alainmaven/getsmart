provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "GETSMART"
      Environment = "dev"
      ManagedBy   = "Terraform"
    }
  }
}
