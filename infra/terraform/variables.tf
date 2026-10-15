variable "project" {
  description = "Name prefix for every resource."
  type        = string
  default     = "access-control-plane"
}

variable "region" {
  description = "AWS region."
  type        = string
  default     = "eu-west-2"
}

variable "image_tag" {
  description = "Backend image tag in ECR to run. CI pushes the git SHA and 'latest'."
  type        = string
  default     = "latest"
}

variable "db_instance_class" {
  description = "RDS instance size."
  type        = string
  default     = "db.t4g.micro"
}

variable "deletion_protection" {
  description = "Protect the database from accidental deletion."
  type        = bool
  default     = true
}

variable "llm_model" {
  description = "Optional 'provider:model' for the rationale step. Empty uses the template."
  type        = string
  default     = ""
}

variable "github_repository" {
  description = "GitHub 'owner/repo' allowed to deploy through OIDC. Empty skips the deploy role."
  type        = string
  default     = ""
}

variable "create_github_oidc_provider" {
  description = "Create the GitHub OIDC identity provider. Set false if the account already has one."
  type        = bool
  default     = true
}
