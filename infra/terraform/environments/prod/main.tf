provider "aws" {
  region = var.region
  default_tags { tags = { Application = "open-civic-ai", Environment = "prod", Owner = "platform" } }
}
module "platform" {
  source = "../../modules/platform"
  name = "open-civic-ai"
 environment = "prod"
 region = var.region
 vpc_cidr = "10.60.0.0/16"
  domain_name = var.domain_name
 hosted_zone_id = var.hosted_zone_id
  api_image = var.api_image
 web_image = var.web_image
 worker_image = var.worker_image
 sandbox_image = var.sandbox_image
  api_desired_count = 3
 web_desired_count = 3
 worker_desired_count = 3
  api_cpu = 2048
 api_memory = 4096
 web_cpu = 1024
 web_memory = 2048
 worker_cpu = 4096
 worker_memory = 8192
  db_instance_class = "db.r7g.xlarge"
 db_allocated_storage = 250
 db_max_allocated_storage = 2000
  redis_node_type = "cache.r7g.xlarge"
 single_nat_gateway = false
 enable_deletion_protection = true
  log_retention_days = 365
 monthly_budget_usd = 8000
 alarm_email = var.alarm_email
}
output "platform" { value = module.platform
 sensitive = true }
