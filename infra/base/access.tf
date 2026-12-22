locals {
  partition         = data.aws_partition.current.partition
  account           = data.aws_caller_identity.current.account_id
  ec2_arn           = "arn:${local.partition}:ec2:${var.region}:${local.account}"
  iam_arn           = "arn:${local.partition}:iam::${local.account}"
  session_prefix    = "${var.project}-session-"
  session_bucket    = "arn:${local.partition}:s3:::${local.session_prefix}*"
  session_role      = "${local.iam_arn}:role/${local.session_prefix}*"
  session_profile   = "${local.iam_arn}:instance-profile/${local.session_prefix}*"
  machine_type      = "g6.2xlarge"
  ami_parameter_arn = "arn:${local.partition}:ssm:${var.region}::parameter/aws/service/deeplearning/ami/*"
}

resource "aws_iam_policy" "session_manager" {
  name        = "${var.project}-session-manager"
  description = "Only what Session Manager needs on the machine"
  policy      = data.aws_iam_policy_document.session_manager.json
}

data "aws_iam_policy_document" "session_manager" {
  statement {
    sid = "SessionManagerAgent"

    actions = [
      "ssm:UpdateInstanceInformation",
      "ssmmessages:CreateControlChannel",
      "ssmmessages:CreateDataChannel",
      "ssmmessages:OpenControlChannel",
      "ssmmessages:OpenDataChannel",
    ]

    resources = ["*"]
  }
}

data "aws_iam_policy_document" "operator_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "AWS"
      identifiers = [data.aws_caller_identity.current.arn]
    }
  }
}

resource "aws_iam_role" "operator" {
  name               = "${var.project}-operator"
  assume_role_policy = data.aws_iam_policy_document.operator_trust.json

  lifecycle {
    precondition {
      condition     = strcontains(data.aws_caller_identity.current.arn, ":user/")
      error_message = "Apply the base with the author's IAM user, which becomes the only principal that can assume the role."
    }
  }
}

resource "aws_iam_role_policy" "operator_state" {
  name   = "state-and-session-buckets"
  role   = aws_iam_role.operator.id
  policy = data.aws_iam_policy_document.operator_storage.json
}

resource "aws_iam_role_policy" "operator_machine" {
  name   = "session-machine"
  role   = aws_iam_role.operator.id
  policy = data.aws_iam_policy_document.operator_compute.json
}

resource "aws_iam_role_policy" "operator_identity" {
  name   = "session-identity-and-checks"
  role   = aws_iam_role.operator.id
  policy = data.aws_iam_policy_document.operator_identity.json
}

data "aws_iam_policy_document" "operator_storage" {
  statement {
    sid       = "FindProjectBuckets"
    actions   = ["s3:ListAllMyBuckets"]
    resources = ["*"]
  }

  statement {
    sid       = "ListState"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.state.arn]
  }

  statement {
    sid       = "UseState"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.state.arn}/session/*"]
  }

  statement {
    sid       = "ManageSessionBuckets"
    actions   = ["s3:*"]
    resources = [local.session_bucket, "${local.session_bucket}/*"]
  }
}

data "aws_iam_policy_document" "operator_compute" {
  statement {
    sid       = "ReadComputeAndNetwork"
    actions   = ["ec2:Describe*"]
    resources = ["*"]
  }

  statement {
    sid       = "LaunchOnlyTheTaggedMachineType"
    actions   = ["ec2:RunInstances"]
    resources = ["${local.ec2_arn}:instance/*"]

    condition {
      test     = "StringEquals"
      variable = "aws:RequestTag/project"
      values   = [var.project]
    }

    condition {
      test     = "StringEquals"
      variable = "ec2:InstanceType"
      values   = [local.machine_type]
    }
  }

  statement {
    sid     = "LaunchSupportingResources"
    actions = ["ec2:RunInstances"]

    resources = [
      "${local.ec2_arn}:volume/*",
      "${local.ec2_arn}:network-interface/*",
      "${local.ec2_arn}:subnet/*",
      "${local.ec2_arn}:security-group/*",
      "arn:${local.partition}:ec2:${var.region}::image/*",
      "arn:${local.partition}:ec2:${var.region}::snapshot/*",
    ]
  }

  statement {
    sid       = "CreateTaggedSecurityGroup"
    actions   = ["ec2:CreateSecurityGroup"]
    resources = ["${local.ec2_arn}:security-group/*"]

    condition {
      test     = "StringEquals"
      variable = "aws:RequestTag/project"
      values   = [var.project]
    }
  }

  statement {
    sid       = "CreateSecurityGroupInVpc"
    actions   = ["ec2:CreateSecurityGroup"]
    resources = ["${local.ec2_arn}:vpc/*"]
  }

  statement {
    sid       = "TagWhileCreating"
    actions   = ["ec2:CreateTags"]
    resources = ["${local.ec2_arn}:*/*"]

    condition {
      test     = "StringEquals"
      variable = "ec2:CreateAction"
      values   = ["RunInstances", "CreateSecurityGroup"]
    }
  }

  statement {
    sid = "ChangeOnlyProjectResources"

    actions = [
      "ec2:TerminateInstances",
      "ec2:ModifyInstanceAttribute",
      "ec2:CreateTags",
      "ec2:DeleteTags",
      "ec2:DeleteSecurityGroup",
      "ec2:AuthorizeSecurityGroupEgress",
      "ec2:RevokeSecurityGroupEgress",
    ]

    resources = ["${local.ec2_arn}:*/*"]

    condition {
      test     = "StringEquals"
      variable = "aws:ResourceTag/project"
      values   = [var.project]
    }
  }

  statement {
    sid       = "ResolveTheMachineImage"
    actions   = ["ssm:GetParameter", "ssm:GetParameters"]
    resources = [local.ami_parameter_arn]
  }

  statement {
    sid       = "OpenSessionOnProjectMachine"
    actions   = ["ssm:StartSession"]
    resources = ["${local.ec2_arn}:instance/*"]

    condition {
      test     = "StringEquals"
      variable = "ssm:resourceTag/project"
      values   = [var.project]
    }
  }

  statement {
    sid       = "UseTheDefaultShellDocument"
    actions   = ["ssm:StartSession"]
    resources = ["arn:${local.partition}:ssm:${var.region}:${local.account}:document/SSM-SessionManagerRunShell"]
  }

  statement {
    sid       = "EndOwnSessions"
    actions   = ["ssm:TerminateSession", "ssm:ResumeSession"]
    resources = ["arn:${local.partition}:ssm:${var.region}:${local.account}:session/*"]
  }
}

data "aws_iam_policy_document" "operator_identity" {
  statement {
    sid = "ManageSessionRole"

    actions = [
      "iam:CreateRole",
      "iam:DeleteRole",
      "iam:GetRole",
      "iam:TagRole",
      "iam:ListRolePolicies",
      "iam:ListAttachedRolePolicies",
      "iam:ListInstanceProfilesForRole",
    ]

    resources = [local.session_role]
  }

  statement {
    sid       = "AttachOnlyTheSessionManagerPolicy"
    actions   = ["iam:AttachRolePolicy", "iam:DetachRolePolicy"]
    resources = [local.session_role]

    condition {
      test     = "ArnEquals"
      variable = "iam:PolicyARN"
      values   = [aws_iam_policy.session_manager.arn]
    }
  }

  statement {
    sid = "ManageSessionInstanceProfile"

    actions = [
      "iam:CreateInstanceProfile",
      "iam:DeleteInstanceProfile",
      "iam:GetInstanceProfile",
      "iam:TagInstanceProfile",
      "iam:AddRoleToInstanceProfile",
      "iam:RemoveRoleFromInstanceProfile",
    ]

    resources = [local.session_profile]
  }

  statement {
    sid       = "PassSessionRoleOnlyToEc2"
    actions   = ["iam:PassRole"]
    resources = [local.session_role]

    condition {
      test     = "StringEqualsIfExists"
      variable = "iam:PassedToService"
      values   = ["ec2.amazonaws.com"]
    }
  }

  statement {
    sid       = "ReadTheSessionManagerPolicy"
    actions   = ["iam:GetPolicy", "iam:GetPolicyVersion"]
    resources = [aws_iam_policy.session_manager.arn]
  }

  statement {
    sid       = "FindLeftovers"
    actions   = ["iam:ListRoles", "iam:ListInstanceProfiles", "iam:ListPolicies"]
    resources = ["*"]
  }

  statement {
    sid       = "SeeTheBudget"
    actions   = ["budgets:ViewBudget"]
    resources = ["arn:${local.partition}:budgets::${local.account}:budget/${var.project}-*"]
  }
}
