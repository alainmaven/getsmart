output "documents_bucket_name" {
  description = "Dev documents bucket name"
  value       = module.storage.bucket_name
}

output "documents_bucket_arn" {
  description = "Dev documents bucket ARN"
  value       = module.storage.bucket_arn
}

output "cognito_user_pool_arn" {
  description = "Dev user pool arn"
  value       = module.cognito.user_pool_arn
}

output "cognito_user_pool_id" {
  description = "Dev user pool ID"
  value       = module.cognito.user_pool_id
}

output "cognito_user_pool_issuer_url" {
  description = "Dev user pool issuer url"
  value       = module.cognito.user_pool_issuer_url
}

output "cognito_user_pool_jwks_url" {
  description = "Dev user pool jwks url"
  value       = module.cognito.user_pool_jwks_url
}

output "cognito_user_pool_dev_cli_client_id" {
  description = "DEV user pool dev cli client ID"
  value       = module.cognito.user_pool_dev_cli_client_id
}
