module "storage" {
  source = "../../modules/storage"

  environment = var.environment
}

module "iam" {
  source = "../../modules/iam"

  environment = var.environment
  bucket_arn  = module.storage.bucket_arn
}

module "cognito" {
  source = "../../modules/cognito"

  environment           = var.environment
  enable_dev_cli_client = var.enable_dev_cli_client
}
