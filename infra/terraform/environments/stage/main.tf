provider "aws" {
  region = var.region
  default_tags { tags = { Application = "open-civic-ai", Environment = "stage", Owner = "platform" } }
}
module "platform" {
  source = "../../modules/platform"
  name = "open-civic-ai"
 environment = "stage"
 region = var.region
 vpc_cidr = "10.50.0.0/16"
  domain_name = var.domain_name
 hosted_zone_id = var.hosted_zone_id
  api_image = var.api_image
 web_image = var.web_image
 worker_image = var.worker_image
 sandbox_image = var.sandbox_image
  api_desired_count = 2
 web_desired_count = 2
 worker_desired_count = 2
  db_instance_class = "db.r7g.large"
 db_allocated_storage = 100
 db_max_allocated_storage = 500
  redis_node_type = "cache.r7g.large"
 single_nat_gateway = false
 enable_deletion_protection = true
  log_retention_days = 90
 monthly_budget_usd = 2000
 alarm_email = var.alarm_email
}
output "platform" { value = module.platform
 sensitive = true }
