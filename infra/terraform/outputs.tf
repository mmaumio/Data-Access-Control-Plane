output "app_url" {
  description = "Public URL of the app (CloudFront)."
  value       = "https://${aws_cloudfront_distribution.main.domain_name}"
}

output "api_url" {
  description = "Direct App Runner URL of the API."
  value       = "https://${aws_apprunner_service.backend.service_url}"
}

output "ecr_repository_url" {
  value = aws_ecr_repository.backend.repository_url
}

output "frontend_bucket" {
  value = aws_s3_bucket.frontend.bucket
}

output "cloudfront_distribution_id" {
  value = aws_cloudfront_distribution.main.id
}

output "apprunner_service_arn" {
  value = aws_apprunner_service.backend.arn
}

output "github_deploy_role_arn" {
  description = "Set as the AWS_DEPLOY_ROLE_ARN repository variable in GitHub."
  value       = local.deploy_enabled ? aws_iam_role.github_deploy[0].arn : null
}
