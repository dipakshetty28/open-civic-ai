provider "aws" {
  region = var.region
  default_tags { tags = { Application = "open-civic-ai", Environment = "dev", Owner = "platform" } }
}
module "platform" {
  source = "../../modules/platform"
  name = "open-civic-ai"
 environment = "dev"
 region = var.region
 vpc_cidr = "10.40.0.0/16"
  domain_name = var.domain_name
 hosted_zone_id = var.hosted_zone_id
  api_image = var.api_image
 web_image = var.web_image
 worker_image = var.worker_image
 sandbox_image = var.sandbox_image
  api_desired_count = 1
 web_desired_count = 1
 worker_desired_count = 1
  api_cpu = 512
 api_memory = 1024
 web_cpu = 512
 web_memory = 1024
 worker_cpu = 1024
 worker_memory = 2048
  db_instance_class = "db.t4g.medium"
 db_allocated_storage = 50
 db_max_allocated_storage = 200
  redis_node_type = "cache.t4g.small"
 single_nat_gateway = true
 enable_deletion_protection = false
  log_retention_days = 30
 monthly_budget_usd = 750
 alarm_email = var.alarm_email
}
output "platform" { value = module.platform
 sensitive = true }
