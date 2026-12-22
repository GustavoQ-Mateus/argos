variable "project" {
  type    = string
  default = "argos"
}

variable "expected_account_id" {
  type      = string
  sensitive = true

  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_account_id))
    error_message = "expected_account_id must have 12 digits."
  }
}

variable "provider_max_retries" {
  type    = number
  default = 25
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "instance_type" {
  type    = string
  default = "g6.2xlarge"
}

variable "availability_zone" {
  type    = string
  default = ""
}

variable "ami_parameter" {
  type    = string
  default = "/aws/service/deeplearning/ami/x86_64/base-oss-nvidia-driver-gpu-ubuntu-22.04/latest/ami-id"
}

variable "root_volume_gb" {
  type    = number
  default = 150
}

variable "max_minutes" {
  type    = number
  default = 360

  validation {
    condition     = var.max_minutes >= 5 && var.max_minutes <= 360
    error_message = "max_minutes must be between 5 and 360."
  }
}

variable "idle_minutes" {
  type    = number
  default = 30

  validation {
    condition     = var.idle_minutes >= 3 && var.idle_minutes <= 360
    error_message = "idle_minutes must be between 3 and 360."
  }
}

variable "run_tests" {
  type    = string
  default = "none"

  validation {
    condition     = can(regex("^(none|[a-z0-9]+(,[a-z0-9]+)*)$", var.run_tests))
    error_message = "run_tests must be none or a comma separated list of test ids."
  }
}

variable "bundle_path" {
  type    = string
  default = ""
}

variable "bundle_sha256" {
  type    = string
  default = ""
}

variable "aws_cli_version" {
  type    = string
  default = "2.44.2"
}
