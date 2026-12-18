variable "aws_region" {
  description = "AWS region for deployment"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "enable_dev_cli_client" {
  description = "Enabling DEV CLI Client"
  type        = bool
  default     = true
}
