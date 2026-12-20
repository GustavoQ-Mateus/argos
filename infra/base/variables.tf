variable "project" {
  type    = string
  default = "argos"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "budget_email" {
  type      = string
  sensitive = true

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+$", var.budget_email))
    error_message = "budget_email must be an email address."
  }
}

variable "monthly_budget_usd" {
  type    = number
  default = 20
}

variable "budget_alert_percentages" {
  type    = list(number)
  default = [50, 80, 100]
}
