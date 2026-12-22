terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }

  backend "s3" {}
}

provider "aws" {
  region              = var.region
  allowed_account_ids = [var.expected_account_id]
  max_retries         = var.provider_max_retries

  default_tags {
    tags = {
      project = var.project
    }
  }
}
