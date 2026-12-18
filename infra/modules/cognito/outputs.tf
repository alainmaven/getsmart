output "user_pool_id" {
  description = "Cognito user pool ID"
  value       = aws_cognito_user_pool.users.id
}

output "user_pool_arn" {
  description = "Cognito user pool ARN, for IAM policies"
  value       = aws_cognito_user_pool.users.arn
}

output "user_pool_issuer_url" {
  description = "Issuer URL"
  value       = "https://${aws_cognito_user_pool.users.endpoint}"
}

output "user_pool_jwks_url" {
  description = "JSON Web Key Set URL"
  value       = "https://${aws_cognito_user_pool.users.endpoint}/.well-known/jwks.json"
}

output "user_pool_dev_cli_client_id" {
  description = "Client ID for DEV CLI"
  value       = one(aws_cognito_user_pool_client.dev_cli[*].id)
}
