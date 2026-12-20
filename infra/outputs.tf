output "bucket" {
  value     = aws_s3_bucket.session.id
  sensitive = true
}

output "instance_id" {
  value     = aws_instance.machine.id
  sensitive = true
}
