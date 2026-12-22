output "state_bucket" {
  value     = aws_s3_bucket.state.id
  sensitive = true
}

output "operator_role_arn" {
  value     = aws_iam_role.operator.arn
  sensitive = true
}
