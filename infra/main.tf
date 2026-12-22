data "aws_caller_identity" "current" {}

data "aws_partition" "current" {}

data "aws_ssm_parameter" "machine_image" {
  name = var.ami_parameter
}

data "aws_ami" "machine" {
  owners = ["amazon"]

  filter {
    name   = "image-id"
    values = [data.aws_ssm_parameter.machine_image.insecure_value]
  }
}

data "aws_vpc" "default" {
  default = true
}

data "aws_ec2_instance_type_offerings" "machine" {
  location_type = "availability-zone"

  filter {
    name   = "instance-type"
    values = [var.instance_type]
  }
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }

  filter {
    name   = "default-for-az"
    values = ["true"]
  }

  filter {
    name   = "availability-zone"
    values = var.availability_zone == "" ? data.aws_ec2_instance_type_offerings.machine.locations : [var.availability_zone]
  }
}

locals {
  session_prefix     = "${var.project}-session-"
  session_policy_arn = "arn:${data.aws_partition.current.partition}:iam::${data.aws_caller_identity.current.account_id}:policy/${var.project}-session-manager"
  bundle_key         = "bundle/bundle.zip"

  image_root_sizes = [
    for mapping in data.aws_ami.machine.block_device_mappings : tonumber(mapping.ebs.volume_size)
    if mapping.device_name == data.aws_ami.machine.root_device_name
  ]
}

resource "aws_s3_bucket" "session" {
  bucket_prefix = local.session_prefix
  force_destroy = true

  lifecycle {
    precondition {
      condition     = strcontains(data.aws_caller_identity.current.arn, ":assumed-role/${var.project}-operator/")
      error_message = "Apply the session with a temporary session of the operator role."
    }
  }
}

resource "aws_s3_bucket_public_access_block" "session" {
  bucket                  = aws_s3_bucket.session.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Accepted risk N-05 of the threat model: encrypted with the S3 managed key, without the cost of a customer key.
#trivy:ignore:AWS-0132
resource "aws_s3_bucket_server_side_encryption_configuration" "session" {
  bucket = aws_s3_bucket.session.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "session" {
  bucket = aws_s3_bucket.session.id

  rule {
    id     = "expire-after-seven-days"
    status = "Enabled"

    filter {}

    expiration {
      days = 7
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

data "aws_iam_policy_document" "session_bucket" {
  statement {
    sid       = "DenyPlainHttp"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.session.arn, "${aws_s3_bucket.session.arn}/*"]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }

  statement {
    sid       = "MachineReadsTheBundle"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.session.arn}/bundle/*"]

    principals {
      type        = "AWS"
      identifiers = [aws_iam_role.machine.arn]
    }
  }

  statement {
    sid       = "MachineWritesResults"
    actions   = ["s3:PutObject", "s3:AbortMultipartUpload"]
    resources = ["${aws_s3_bucket.session.arn}/results/*", "${aws_s3_bucket.session.arn}/logs/*"]

    principals {
      type        = "AWS"
      identifiers = [aws_iam_role.machine.arn]
    }
  }
}

resource "aws_s3_bucket_policy" "session" {
  bucket     = aws_s3_bucket.session.id
  policy     = data.aws_iam_policy_document.session_bucket.json
  depends_on = [aws_s3_bucket_public_access_block.session]
}

resource "aws_s3_object" "bundle" {
  count       = var.bundle_path == "" ? 0 : 1
  bucket      = aws_s3_bucket.session.id
  key         = local.bundle_key
  source      = var.bundle_path
  source_hash = var.bundle_sha256
}

data "aws_iam_policy_document" "machine_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "machine" {
  name_prefix        = local.session_prefix
  assume_role_policy = data.aws_iam_policy_document.machine_trust.json
}

resource "aws_iam_role_policy_attachment" "session_manager" {
  role       = aws_iam_role.machine.name
  policy_arn = local.session_policy_arn
}

resource "aws_iam_instance_profile" "machine" {
  name_prefix = local.session_prefix
  role        = aws_iam_role.machine.name
}

resource "aws_security_group" "machine" {
  name_prefix = local.session_prefix
  description = "No inbound traffic. Outbound web access to download images and reach AWS."
  vpc_id      = data.aws_vpc.default.id

  # Accepted risk N-04 of the threat model: outbound only, no inbound rule, on a machine that lives for one session.
  #trivy:ignore:AWS-0104
  egress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # Accepted risk N-04 of the threat model: outbound only, no inbound rule, on a machine that lives for one session.
  #trivy:ignore:AWS-0104
  egress {
    description = "HTTP for operating system packages"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "machine" {
  ami                                  = data.aws_ssm_parameter.machine_image.insecure_value
  instance_type                        = var.instance_type
  subnet_id                            = sort(data.aws_subnets.default.ids)[0]
  associate_public_ip_address          = true
  vpc_security_group_ids               = [aws_security_group.machine.id]
  iam_instance_profile                 = aws_iam_instance_profile.machine.name
  instance_initiated_shutdown_behavior = "terminate"
  user_data_replace_on_change          = true

  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    region          = var.region
    bucket          = aws_s3_bucket.session.id
    bundle_key      = local.bundle_key
    bundle_sha256   = var.bundle_sha256
    max_minutes     = var.max_minutes
    idle_minutes    = var.idle_minutes
    run_tests       = var.run_tests
    image_id        = data.aws_ssm_parameter.machine_image.insecure_value
    aws_cli_version = var.aws_cli_version
  })

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = max(var.root_volume_gb, local.image_root_sizes...)
    encrypted             = true
    delete_on_termination = true
  }

  volume_tags = {
    project = var.project
  }

  tags = {
    Name = "${var.project}-session"
  }

  lifecycle {
    precondition {
      condition = (
        var.availability_zone == "" ||
        contains(data.aws_ec2_instance_type_offerings.machine.locations, var.availability_zone)
      )
      error_message = "The instance type is not offered in the chosen zone."
    }
  }

  depends_on = [
    aws_iam_role_policy_attachment.session_manager,
    aws_s3_bucket_policy.session,
    aws_s3_object.bundle,
  ]
}
