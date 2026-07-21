locals {
  prefix      = "${var.name}-${var.environment}"
  origin_name = "origin.${var.domain_name}"
  common_tags = merge(var.tags, {
    Application = var.name
    Environment = var.environment
    ManagedBy   = "Terraform"
  })
  queues = toset(["ingestion", "indexing", "evaluation", "export"])
}

data "aws_caller_identity" "current" {}
data "aws_availability_zones" "available" { state = "available" }

data "aws_iam_policy_document" "service_logs" {
  statement {
    principals { type = "Service"
 identifiers = ["delivery.logs.amazonaws.com"] }
    actions = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.logs.arn}/*"]
    condition { test = "StringEquals"
 variable = "s3:x-amz-acl"
 values = ["bucket-owner-full-control"] }
  }
  statement {
    principals { type = "Service"
 identifiers = ["delivery.logs.amazonaws.com"] }
    actions = ["s3:GetBucketAcl"]
    resources = [aws_s3_bucket.logs.arn]
  }
  statement {
    principals { type = "Service"
 identifiers = ["logdelivery.elasticloadbalancing.amazonaws.com"] }
    actions = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.logs.arn}/alb/AWSLogs/${data.aws_caller_identity.current.account_id}/*"]
  }
}


resource "aws_kms_key" "main" {
  description             = "${local.prefix} application data"
  deletion_window_in_days = var.environment == "prod" ? 30 : 7
  enable_key_rotation     = true
  tags                    = local.common_tags
}
resource "aws_kms_alias" "main" { name = "alias/${local.prefix}"
 target_key_id = aws_kms_key.main.key_id }

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags = merge(local.common_tags, { Name = "${local.prefix}-vpc" })
}
resource "aws_internet_gateway" "main" { vpc_id = aws_vpc.main.id
 tags = merge(local.common_tags, { Name = "${local.prefix}-igw" }) }

resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.main.id
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  cidr_block              = cidrsubnet(var.vpc_cidr, 4, count.index)
  map_public_ip_on_launch = false
  tags = merge(local.common_tags, { Name = "${local.prefix}-public-${count.index + 1}", Tier = "public" })
}
resource "aws_subnet" "private" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  availability_zone = data.aws_availability_zones.available.names[count.index]
  cidr_block        = cidrsubnet(var.vpc_cidr, 4, count.index + 4)
  tags = merge(local.common_tags, { Name = "${local.prefix}-private-${count.index + 1}", Tier = "private" })
}
resource "aws_subnet" "isolated" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  availability_zone = data.aws_availability_zones.available.names[count.index]
  cidr_block        = cidrsubnet(var.vpc_cidr, 4, count.index + 8)
  tags = merge(local.common_tags, { Name = "${local.prefix}-isolated-${count.index + 1}", Tier = "isolated" })
}
resource "aws_eip" "nat" { count = var.single_nat_gateway ? 1 : 2
 domain = "vpc"
 tags = local.common_tags }
resource "aws_nat_gateway" "main" {
  count         = var.single_nat_gateway ? 1 : 2
  allocation_id = aws_eip.nat[count.index].id
  subnet_id     = aws_subnet.public[count.index].id
  depends_on    = [aws_internet_gateway.main]
  tags          = merge(local.common_tags, { Name = "${local.prefix}-nat-${count.index + 1}" })
}
resource "aws_route_table" "public" { vpc_id = aws_vpc.main.id
 tags = local.common_tags }
resource "aws_route" "public" { route_table_id = aws_route_table.public.id
 destination_cidr_block = "0.0.0.0/0"
 gateway_id = aws_internet_gateway.main.id }
resource "aws_route_table_association" "public" { count = 2
 subnet_id = aws_subnet.public[count.index].id
 route_table_id = aws_route_table.public.id }
resource "aws_route_table" "private" { count = 2
 vpc_id = aws_vpc.main.id
 tags = local.common_tags }
resource "aws_route" "private" {
  count                  = 2
  route_table_id         = aws_route_table.private[count.index].id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.main[var.single_nat_gateway ? 0 : count.index].id
}
resource "aws_route_table_association" "private" { count = 2
 subnet_id = aws_subnet.private[count.index].id
 route_table_id = aws_route_table.private[count.index].id }
resource "aws_route_table" "isolated" { count = 2
 vpc_id = aws_vpc.main.id
 tags = local.common_tags }
resource "aws_route_table_association" "isolated" { count = 2
 subnet_id = aws_subnet.isolated[count.index].id
 route_table_id = aws_route_table.isolated[count.index].id }

resource "aws_security_group" "endpoints" { name = "${local.prefix}-endpoints"
 vpc_id = aws_vpc.main.id
 tags = local.common_tags }
resource "aws_vpc_security_group_ingress_rule" "endpoints_https" { security_group_id = aws_security_group.endpoints.id
 cidr_ipv4 = var.vpc_cidr
 from_port = 443
 to_port = 443
 ip_protocol = "tcp" }
resource "aws_vpc_endpoint" "s3" { vpc_id = aws_vpc.main.id
 service_name = "com.amazonaws.${var.region}.s3"
 vpc_endpoint_type = "Gateway"
 route_table_ids = concat(aws_route_table.private[*].id, aws_route_table.isolated[*].id)
 tags = local.common_tags }
resource "aws_vpc_endpoint" "interfaces" {
  for_each            = toset(["ecr.api", "ecr.dkr", "logs", "secretsmanager", "sqs", "sts", "kms", "xray", "monitoring"])
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.${var.region}.${each.value}"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = aws_subnet.private[*].id
  security_group_ids  = [aws_security_group.endpoints.id]
  tags                = local.common_tags
}

resource "aws_s3_bucket" "artifacts" { bucket = "${local.prefix}-artifacts-${data.aws_caller_identity.current.account_id}"
 force_destroy = false
 tags = local.common_tags }
resource "aws_s3_bucket_versioning" "artifacts" { bucket = aws_s3_bucket.artifacts.id
 versioning_configuration { status = "Enabled" } }
resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" { bucket = aws_s3_bucket.artifacts.id
 rule { apply_server_side_encryption_by_default { kms_master_key_id = aws_kms_key.main.arn
 sse_algorithm = "aws:kms" }
 bucket_key_enabled = true } }
resource "aws_s3_bucket_public_access_block" "artifacts" { bucket = aws_s3_bucket.artifacts.id
 block_public_acls = true
 block_public_policy = true
 ignore_public_acls = true
 restrict_public_buckets = true }
resource "aws_s3_bucket_lifecycle_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  rule { id = "raw-retention"
 status = "Enabled"
 filter { prefix = "raw/" }
 noncurrent_version_transition { noncurrent_days = 30
 storage_class = "GLACIER_IR" }
 abort_incomplete_multipart_upload { days_after_initiation = 7 } }
  rule { id = "exports-expiry"
 status = "Enabled"
 filter { prefix = "exports/" }
 expiration { days = 30 } }
}
resource "aws_s3_bucket" "logs" { bucket = "${local.prefix}-logs-${data.aws_caller_identity.current.account_id}"
 force_destroy = false
 tags = local.common_tags }
resource "aws_s3_bucket_ownership_controls" "logs" { bucket = aws_s3_bucket.logs.id
 rule { object_ownership = "BucketOwnerPreferred" } }
resource "aws_s3_bucket_server_side_encryption_configuration" "logs" { bucket = aws_s3_bucket.logs.id
 rule { apply_server_side_encryption_by_default { sse_algorithm = "AES256" } } }
resource "aws_s3_bucket_public_access_block" "logs" { bucket = aws_s3_bucket.logs.id
 block_public_acls = true
 block_public_policy = true
 ignore_public_acls = true
 restrict_public_buckets = true }
resource "aws_s3_bucket_policy" "logs" { bucket = aws_s3_bucket.logs.id
 policy = data.aws_iam_policy_document.service_logs.json }

resource "aws_sqs_queue" "dlq" {
  for_each                  = local.queues
  name                      = "${local.prefix}-${each.key}-dlq"
  message_retention_seconds = 1209600
  kms_master_key_id         = aws_kms_key.main.arn
  tags                      = local.common_tags
}
resource "aws_sqs_queue" "main" {
  for_each                   = local.queues
  name                       = "${local.prefix}-${each.key}"
  visibility_timeout_seconds = each.key == "ingestion" ? 900 : 300
  message_retention_seconds  = 345600
  receive_wait_time_seconds  = 20
  kms_master_key_id          = aws_kms_key.main.arn
  redrive_policy = jsonencode({ deadLetterTargetArn = aws_sqs_queue.dlq[each.key].arn, maxReceiveCount = 5 })
  tags = local.common_tags
}

resource "aws_security_group" "ecs" { name = "${local.prefix}-ecs"
 vpc_id = aws_vpc.main.id
 tags = local.common_tags }
resource "aws_vpc_security_group_egress_rule" "ecs_all" { security_group_id = aws_security_group.ecs.id
 cidr_ipv4 = "0.0.0.0/0"
 ip_protocol = "-1" }
resource "aws_security_group" "alb" { name = "${local.prefix}-alb"
 vpc_id = aws_vpc.main.id
 tags = local.common_tags }
resource "aws_vpc_security_group_ingress_rule" "alb_http" { security_group_id = aws_security_group.alb.id
 cidr_ipv4 = "0.0.0.0/0"
 from_port = 80
 to_port = 80
 ip_protocol = "tcp" }
resource "aws_vpc_security_group_ingress_rule" "alb_https" { security_group_id = aws_security_group.alb.id
 cidr_ipv4 = "0.0.0.0/0"
 from_port = 443
 to_port = 443
 ip_protocol = "tcp" }
resource "aws_vpc_security_group_egress_rule" "alb_ecs" { security_group_id = aws_security_group.alb.id
 referenced_security_group_id = aws_security_group.ecs.id
 ip_protocol = "-1" }
resource "aws_vpc_security_group_ingress_rule" "ecs_api" { security_group_id = aws_security_group.ecs.id
 referenced_security_group_id = aws_security_group.alb.id
 from_port = 8000
 to_port = 8000
 ip_protocol = "tcp" }
resource "aws_vpc_security_group_ingress_rule" "ecs_web" { security_group_id = aws_security_group.ecs.id
 referenced_security_group_id = aws_security_group.alb.id
 from_port = 3000
 to_port = 3000
 ip_protocol = "tcp" }

resource "aws_security_group" "database" { name = "${local.prefix}-database"
 vpc_id = aws_vpc.main.id
 tags = local.common_tags }
resource "aws_vpc_security_group_ingress_rule" "database" { security_group_id = aws_security_group.database.id
 referenced_security_group_id = aws_security_group.ecs.id
 from_port = 5432
 to_port = 5432
 ip_protocol = "tcp" }
resource "aws_security_group" "redis" { name = "${local.prefix}-redis"
 vpc_id = aws_vpc.main.id
 tags = local.common_tags }
resource "aws_vpc_security_group_ingress_rule" "redis" { security_group_id = aws_security_group.redis.id
 referenced_security_group_id = aws_security_group.ecs.id
 from_port = 6379
 to_port = 6379
 ip_protocol = "tcp" }

resource "aws_db_subnet_group" "main" { name = "${local.prefix}-db"
 subnet_ids = aws_subnet.isolated[*].id
 tags = local.common_tags }
resource "aws_db_parameter_group" "main" {
  name   = "${local.prefix}-postgres17"
  family = "postgres17"
  parameter { name = "rds.force_ssl"
 value = "1" }
  parameter { name = "log_min_duration_statement"
 value = "1000" }
  tags = local.common_tags
}
resource "aws_iam_role" "rds_monitoring" {
  name = "${local.prefix}-rds-monitoring"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "monitoring.rds.amazonaws.com" }, Action = "sts:AssumeRole" }] })
  tags = local.common_tags
}
resource "aws_iam_role_policy_attachment" "rds_monitoring" {
  role = aws_iam_role.rds_monitoring.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonRDSEnhancedMonitoringRole"
}

resource "aws_db_instance" "main" {
  identifier                     = "${local.prefix}-postgres"
  engine                         = "postgres"
  engine_version                 = var.postgres_engine_version
  instance_class                 = var.db_instance_class
  db_name                        = "open_civic"
  username                       = "open_civic_admin"
  manage_master_user_password    = true
  master_user_secret_kms_key_id  = aws_kms_key.main.key_id
  allocated_storage              = var.db_allocated_storage
  max_allocated_storage          = var.db_max_allocated_storage
  storage_type                   = "gp3"
  storage_encrypted              = true
  kms_key_id                     = aws_kms_key.main.arn
  multi_az                       = true
  db_subnet_group_name           = aws_db_subnet_group.main.name
  vpc_security_group_ids         = [aws_security_group.database.id]
  publicly_accessible            = false
  parameter_group_name           = aws_db_parameter_group.main.name
  backup_retention_period        = var.environment == "prod" ? 35 : 7
  copy_tags_to_snapshot          = true
  auto_minor_version_upgrade     = true
  deletion_protection            = var.enable_deletion_protection
  skip_final_snapshot            = var.environment != "prod"
  final_snapshot_identifier      = var.environment == "prod" ? "${local.prefix}-final" : null
  performance_insights_enabled   = true
  monitoring_interval            = 60
  monitoring_role_arn             = aws_iam_role.rds_monitoring.arn
  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]
  apply_immediately              = false
  tags                           = local.common_tags
}

resource "aws_elasticache_subnet_group" "main" { name = "${local.prefix}-redis"
 subnet_ids = aws_subnet.isolated[*].id }
resource "aws_elasticache_replication_group" "main" {
  replication_group_id       = "${local.prefix}-redis"
  description                = "OpenCivic cache and rate limits"
  node_type                  = var.redis_node_type
  port                       = 6379
  parameter_group_name       = "default.redis7.cluster.on"
  engine_version             = "7.1"
  num_node_groups            = 1
  replicas_per_node_group    = 1
  automatic_failover_enabled = true
  multi_az_enabled           = true
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  kms_key_id                 = aws_kms_key.main.arn
  subnet_group_name          = aws_elasticache_subnet_group.main.name
  security_group_ids         = [aws_security_group.redis.id]
  snapshot_retention_limit   = var.environment == "prod" ? 7 : 1
  apply_immediately          = false
  tags                       = local.common_tags
}

resource "aws_security_group" "aoss" { name = "${local.prefix}-aoss"
 vpc_id = aws_vpc.main.id
 tags = local.common_tags }
resource "aws_vpc_security_group_ingress_rule" "aoss" { security_group_id = aws_security_group.aoss.id
 referenced_security_group_id = aws_security_group.ecs.id
 from_port = 443
 to_port = 443
 ip_protocol = "tcp" }
resource "aws_opensearchserverless_vpc_endpoint" "main" { name = "${local.prefix}-aoss"
 vpc_id = aws_vpc.main.id
 subnet_ids = aws_subnet.private[*].id
 security_group_ids = [aws_security_group.aoss.id] }
resource "aws_opensearchserverless_security_policy" "encryption" { name = substr("${local.prefix}-enc", 0, 32)
 type = "encryption"
 policy = jsonencode({ Rules = [{ ResourceType = "collection", Resource = ["collection/${local.prefix}"] }], AWSOwnedKey = false, KmsARN = aws_kms_key.main.arn }) }
resource "aws_opensearchserverless_security_policy" "network" { name = substr("${local.prefix}-net", 0, 32)
 type = "network"
 policy = jsonencode([{ Rules = [{ ResourceType = "collection", Resource = ["collection/${local.prefix}"] }, { ResourceType = "dashboard", Resource = ["collection/${local.prefix}"] }], AllowFromPublic = false, SourceVPCEs = [aws_opensearchserverless_vpc_endpoint.main.id] }]) }
resource "aws_opensearchserverless_collection" "main" { name = substr(local.prefix, 0, 32)
 type = "VECTORSEARCH"
 standby_replicas = var.environment == "prod" ? "ENABLED" : "DISABLED"
 tags = local.common_tags
 depends_on = [aws_opensearchserverless_security_policy.encryption, aws_opensearchserverless_security_policy.network] }

resource "aws_cognito_user_pool" "main" {
  name                     = local.prefix
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]
  deletion_protection      = var.enable_deletion_protection ? "ACTIVE" : "INACTIVE"
  admin_create_user_config { allow_admin_create_user_only = !var.allowed_signup }
  password_policy { minimum_length = 14
 require_lowercase = true
 require_numbers = true
 require_symbols = true
 require_uppercase = true
 temporary_password_validity_days = 3 }
  user_pool_add_ons { advanced_security_mode = "ENFORCED" }
  account_recovery_setting { recovery_mechanism { name = "verified_email"
 priority = 1 } }
  tags = local.common_tags
}
resource "aws_cognito_user_pool_domain" "main" { domain = substr(replace(local.prefix, "_", "-"), 0, 63)
 user_pool_id = aws_cognito_user_pool.main.id }
resource "aws_cognito_user_pool_client" "web" {
  name                                 = "${local.prefix}-web"
  user_pool_id                         = aws_cognito_user_pool.main.id
  generate_secret                      = false
  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid", "email", "profile"]
  callback_urls                        = ["https://${var.domain_name}/api/auth/callback"]
  logout_urls                          = ["https://${var.domain_name}"]
  supported_identity_providers         = ["COGNITO"]
  prevent_user_existence_errors        = "ENABLED"
  enable_token_revocation              = true
  access_token_validity                = 60
  id_token_validity                    = 60
  refresh_token_validity               = 30
  token_validity_units { access_token = "minutes"
 id_token = "minutes"
 refresh_token = "days" }
}

resource "aws_ecr_repository" "app" {
  for_each             = toset(["api", "web", "worker", "sandbox"])
  name                 = "${local.prefix}/${each.key}"
  image_tag_mutability = "IMMUTABLE"
  encryption_configuration { encryption_type = "KMS"
 kms_key = aws_kms_key.main.arn }
  image_scanning_configuration { scan_on_push = true }
  tags = local.common_tags
}
resource "aws_ecr_lifecycle_policy" "app" { for_each = aws_ecr_repository.app
 repository = each.value.name
 policy = jsonencode({ rules = [{ rulePriority = 1, description = "Retain recent images", selection = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 50 }, action = { type = "expire" } }] }) }

resource "aws_iam_role" "execution" { name = "${local.prefix}-ecs-execution"
 assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "ecs-tasks.amazonaws.com" }, Action = "sts:AssumeRole" }] })
 tags = local.common_tags }
resource "aws_iam_role_policy_attachment" "execution" { role = aws_iam_role.execution.name
 policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy" }
resource "aws_iam_role_policy" "execution_secrets" {
  role = aws_iam_role.execution.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Action = ["secretsmanager:GetSecretValue", "kms:Decrypt"], Resource = [aws_db_instance.main.master_user_secret[0].secret_arn, aws_kms_key.main.arn] }] })
}
resource "aws_iam_role" "api" { name = "${local.prefix}-api"
 assume_role_policy = aws_iam_role.execution.assume_role_policy
 tags = local.common_tags }
resource "aws_iam_role" "worker" { name = "${local.prefix}-worker"
 assume_role_policy = aws_iam_role.execution.assume_role_policy
 tags = local.common_tags }
resource "aws_iam_role" "web" { name = "${local.prefix}-web"
 assume_role_policy = aws_iam_role.execution.assume_role_policy
 tags = local.common_tags }
resource "aws_iam_role_policy" "api" {
  role = aws_iam_role.api.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"], Resource = [aws_s3_bucket.artifacts.arn, "${aws_s3_bucket.artifacts.arn}/*"] },
    { Effect = "Allow", Action = ["sqs:SendMessage", "sqs:GetQueueAttributes"], Resource = values(aws_sqs_queue.main)[*].arn },
    { Effect = "Allow", Action = ["bedrock:InvokeModel"], Resource = "*" },
    { Effect = "Allow", Action = ["aoss:APIAccessAll"], Resource = aws_opensearchserverless_collection.main.arn },
    { Effect = "Allow", Action = ["secretsmanager:GetSecretValue", "secretsmanager:CreateSecret", "secretsmanager:PutSecretValue", "secretsmanager:TagResource"], Resource = "arn:aws:secretsmanager:${var.region}:${data.aws_caller_identity.current.account_id}:secret:${local.prefix}/sources/*" },
    { Effect = "Allow", Action = ["kms:Encrypt", "kms:Decrypt", "kms:GenerateDataKey"], Resource = aws_kms_key.main.arn }
  ] })
}
resource "aws_iam_role_policy" "worker" {
  role = aws_iam_role.worker.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"], Resource = [aws_s3_bucket.artifacts.arn, "${aws_s3_bucket.artifacts.arn}/*"] },
    { Effect = "Allow", Action = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:ChangeMessageVisibility", "sqs:GetQueueAttributes", "sqs:SendMessage"], Resource = concat(values(aws_sqs_queue.main)[*].arn, values(aws_sqs_queue.dlq)[*].arn) },
    { Effect = "Allow", Action = ["bedrock:InvokeModel"], Resource = "*" },
    { Effect = "Allow", Action = ["aoss:APIAccessAll"], Resource = aws_opensearchserverless_collection.main.arn },
    { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = "arn:aws:secretsmanager:${var.region}:${data.aws_caller_identity.current.account_id}:secret:${local.prefix}/sources/*" },
    { Effect = "Allow", Action = ["kms:Encrypt", "kms:Decrypt", "kms:GenerateDataKey"], Resource = aws_kms_key.main.arn }
  ] })
}
resource "aws_opensearchserverless_access_policy" "data" { name = substr("${local.prefix}-data", 0, 32)
 type = "data"
 policy = jsonencode([{ Rules = [{ ResourceType = "index", Resource = ["index/${local.prefix}/*"], Permission = ["aoss:CreateIndex", "aoss:DeleteIndex", "aoss:UpdateIndex", "aoss:DescribeIndex", "aoss:ReadDocument", "aoss:WriteDocument"] }, { ResourceType = "collection", Resource = ["collection/${local.prefix}"], Permission = ["aoss:DescribeCollectionItems", "aoss:CreateCollectionItems", "aoss:UpdateCollectionItems"] }], Principal = [aws_iam_role.api.arn, aws_iam_role.worker.arn] }]) }

resource "aws_cloudwatch_log_group" "service" { for_each = toset(["api", "web", "worker", "migration"])
 name = "/ecs/${local.prefix}/${each.key}"
 retention_in_days = var.log_retention_days
 kms_key_id = aws_kms_key.main.arn
 tags = local.common_tags }
resource "aws_ecs_cluster" "main" { name = local.prefix
 setting { name = "containerInsights"
 value = "enhanced" }
 tags = local.common_tags }
resource "aws_ecs_cluster_capacity_providers" "main" { cluster_name = aws_ecs_cluster.main.name
 capacity_providers = ["FARGATE", "FARGATE_SPOT"]
 default_capacity_provider_strategy { capacity_provider = "FARGATE"
 weight = 1 } }

locals {
  common_api_env = [
    { name = "OPEN_CIVIC_ENVIRONMENT", value = var.environment },
    { name = "OPEN_CIVIC_AUTH_MODE", value = "cognito" },
    { name = "OPEN_CIVIC_COGNITO_ISSUER", value = "https://cognito-idp.${var.region}.amazonaws.com/${aws_cognito_user_pool.main.id}" },
    { name = "OPEN_CIVIC_COGNITO_AUDIENCE", value = aws_cognito_user_pool_client.web.id },
    { name = "OPEN_CIVIC_SECRET_BACKEND", value = "secretsmanager" },
    { name = "OPEN_CIVIC_SECRETS_REGION", value = var.region },
    { name = "OPEN_CIVIC_DATABASE_HOST", value = aws_db_instance.main.address },
    { name = "OPEN_CIVIC_DATABASE_PORT", value = tostring(aws_db_instance.main.port) },
    { name = "OPEN_CIVIC_DATABASE_NAME", value = aws_db_instance.main.db_name },
    { name = "OPEN_CIVIC_OBJECT_STORE_BACKEND", value = "s3" },
    { name = "OPEN_CIVIC_S3_BUCKET", value = aws_s3_bucket.artifacts.id },
    { name = "OPEN_CIVIC_S3_REGION", value = var.region },
    { name = "OPEN_CIVIC_QUEUE_BACKEND", value = "sqs" },
    { name = "OPEN_CIVIC_SQS_QUEUE_URL", value = aws_sqs_queue.main["ingestion"].url },
    { name = "OPEN_CIVIC_REDIS_URL", value = "rediss://${aws_elasticache_replication_group.main.primary_endpoint_address}:6379/0" },
    { name = "OPEN_CIVIC_OPENSEARCH_URL", value = aws_opensearchserverless_collection.main.collection_endpoint },
    { name = "OPEN_CIVIC_MODEL_PROVIDER", value = var.model_provider },
    { name = "OPEN_CIVIC_MODEL_NAME", value = var.model_name },
    { name = "OPEN_CIVIC_EMBEDDING_PROVIDER", value = var.model_provider },
    { name = "OPEN_CIVIC_EMBEDDING_MODEL", value = var.embedding_model },
    { name = "OPEN_CIVIC_OTEL_EXPORTER_OTLP_ENDPOINT", value = "http://127.0.0.1:4317" },
    { name = "OPEN_CIVIC_PUBLIC_BASE_URL", value = "https://${var.domain_name}" },
    { name = "OPEN_CIVIC_CORS_ORIGINS", value = "https://${var.domain_name}" }
  ]
  db_secrets = [
    { name = "OPEN_CIVIC_DATABASE_USER", valueFrom = "${aws_db_instance.main.master_user_secret[0].secret_arn}:username::" },
    { name = "OPEN_CIVIC_DATABASE_PASSWORD", valueFrom = "${aws_db_instance.main.master_user_secret[0].secret_arn}:password::" }
  ]
  otel_container = {
    name = "otel-collector", image = "public.ecr.aws/aws-observability/aws-otel-collector:v0.45.1", essential = false,
    command = ["--config=env:OTEL_CONFIG"],
    environment = [{ name = "OTEL_CONFIG", value = "receivers:\n  otlp:\n    protocols:\n      grpc:\n        endpoint: 0.0.0.0:4317\nprocessors:\n  batch: {}\nexporters:\n  awsxray: {}\n  awsemf:\n    namespace: OpenCivicAI\nservice:\n  pipelines:\n    traces:\n      receivers: [otlp]\n      processors: [batch]\n      exporters: [awsxray]\n    metrics:\n      receivers: [otlp]\n      processors: [batch]\n      exporters: [awsemf]" }],
    logConfiguration = { logDriver = "awslogs", options = { "awslogs-group" = aws_cloudwatch_log_group.service["api"].name, "awslogs-region" = var.region, "awslogs-stream-prefix" = "otel" } }
  }
}

resource "aws_ecs_task_definition" "api" {
  family = "${local.prefix}-api"
 requires_compatibilities = ["FARGATE"]
 network_mode = "awsvpc"
 cpu = var.api_cpu
 memory = var.api_memory
  execution_role_arn = aws_iam_role.execution.arn
 task_role_arn = aws_iam_role.api.arn
  runtime_platform { operating_system_family = "LINUX"
 cpu_architecture = "X86_64" }
  container_definitions = jsonencode([
    { name = "api", image = var.api_image, essential = true, portMappings = [{ containerPort = 8000, protocol = "tcp" }], environment = local.common_api_env, secrets = local.db_secrets, readonlyRootFilesystem = true, user = "10001", stopTimeout = 60, healthCheck = { command = ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health')\""], interval = 30, timeout = 5, retries = 3, startPeriod = 30 }, logConfiguration = { logDriver = "awslogs", options = { "awslogs-group" = aws_cloudwatch_log_group.service["api"].name, "awslogs-region" = var.region, "awslogs-stream-prefix" = "api" } } },
    local.otel_container
  ])
  tags = local.common_tags
}
resource "aws_ecs_task_definition" "web" {
  family = "${local.prefix}-web"
 requires_compatibilities = ["FARGATE"]
 network_mode = "awsvpc"
 cpu = var.web_cpu
 memory = var.web_memory
  execution_role_arn = aws_iam_role.execution.arn
 task_role_arn = aws_iam_role.web.arn
  runtime_platform { operating_system_family = "LINUX"
 cpu_architecture = "X86_64" }
  container_definitions = jsonencode([{ name = "web", image = var.web_image, essential = true, portMappings = [{ containerPort = 3000, protocol = "tcp" }], environment = [{ name = "APP_ENV", value = var.environment }, { name = "API_BASE_URL", value = "https://${local.origin_name}" }, { name = "COGNITO_DOMAIN", value = "https://${aws_cognito_user_pool_domain.main.domain}.auth.${var.region}.amazoncognito.com" }, { name = "COGNITO_CLIENT_ID", value = aws_cognito_user_pool_client.web.id }, { name = "COGNITO_REDIRECT_URI", value = "https://${var.domain_name}/api/auth/callback" }, { name = "COGNITO_LOGOUT_URI", value = "https://${var.domain_name}" }], readonlyRootFilesystem = true, user = "10001", stopTimeout = 30, logConfiguration = { logDriver = "awslogs", options = { "awslogs-group" = aws_cloudwatch_log_group.service["web"].name, "awslogs-region" = var.region, "awslogs-stream-prefix" = "web" } } }])
  tags = local.common_tags
}
resource "aws_ecs_task_definition" "worker" {
  family = "${local.prefix}-worker"
 requires_compatibilities = ["FARGATE"]
 network_mode = "awsvpc"
 cpu = var.worker_cpu
 memory = var.worker_memory
  execution_role_arn = aws_iam_role.execution.arn
 task_role_arn = aws_iam_role.worker.arn
  runtime_platform { operating_system_family = "LINUX"
 cpu_architecture = "X86_64" }
  container_definitions = jsonencode([{ name = "worker", image = var.worker_image, essential = true, environment = local.common_api_env, secrets = local.db_secrets, readonlyRootFilesystem = true, user = "10001", stopTimeout = 120, logConfiguration = { logDriver = "awslogs", options = { "awslogs-group" = aws_cloudwatch_log_group.service["worker"].name, "awslogs-region" = var.region, "awslogs-stream-prefix" = "worker" } } }, local.otel_container])
  tags = local.common_tags
}
resource "aws_ecs_task_definition" "migration" {
  family = "${local.prefix}-migration"
 requires_compatibilities = ["FARGATE"]
 network_mode = "awsvpc"
 cpu = 512
 memory = 1024
  execution_role_arn = aws_iam_role.execution.arn
 task_role_arn = aws_iam_role.api.arn
  container_definitions = jsonencode([{ name = "migration", image = var.api_image, essential = true, entryPoint = ["alembic"], command = ["upgrade", "head"], environment = local.common_api_env, secrets = local.db_secrets, readonlyRootFilesystem = true, user = "10001", logConfiguration = { logDriver = "awslogs", options = { "awslogs-group" = aws_cloudwatch_log_group.service["migration"].name, "awslogs-region" = var.region, "awslogs-stream-prefix" = "migration" } } }])
  tags = local.common_tags
}

resource "aws_acm_certificate" "main" { domain_name = var.domain_name
 subject_alternative_names = [local.origin_name]
 validation_method = "DNS"
 lifecycle { create_before_destroy = true }
 tags = local.common_tags }
resource "aws_route53_record" "validation" { for_each = { for option in aws_acm_certificate.main.domain_validation_options : option.domain_name => { name = option.resource_record_name, record = option.resource_record_value, type = option.resource_record_type } }
 zone_id = var.hosted_zone_id
 name = each.value.name
 type = each.value.type
 ttl = 60
 records = [each.value.record] }
resource "aws_acm_certificate_validation" "main" { certificate_arn = aws_acm_certificate.main.arn
 validation_record_fqdns = [for record in aws_route53_record.validation : record.fqdn] }

resource "aws_lb" "main" { name = substr("${local.prefix}-alb", 0, 32)
 internal = false
 load_balancer_type = "application"
 security_groups = [aws_security_group.alb.id]
 subnets = aws_subnet.public[*].id
 enable_deletion_protection = var.enable_deletion_protection
 drop_invalid_header_fields = true
 access_logs { bucket = aws_s3_bucket.logs.id
 prefix = "alb"
 enabled = true }
 tags = local.common_tags }
resource "aws_lb_target_group" "web" { name = substr("${local.prefix}-web", 0, 32)
 port = 3000
 protocol = "HTTP"
 vpc_id = aws_vpc.main.id
 target_type = "ip"
 deregistration_delay = 30
 health_check { path = "/"
 matcher = "200-399"
 interval = 30
 healthy_threshold = 2
 unhealthy_threshold = 3 }
 tags = local.common_tags }
resource "aws_lb_target_group" "api" { name = substr("${local.prefix}-api", 0, 32)
 port = 8000
 protocol = "HTTP"
 vpc_id = aws_vpc.main.id
 target_type = "ip"
 deregistration_delay = 60
 health_check { path = "/api/v1/health"
 matcher = "200"
 interval = 30
 healthy_threshold = 2
 unhealthy_threshold = 3 }
 tags = local.common_tags }
resource "aws_lb_listener" "http" { load_balancer_arn = aws_lb.main.arn
 port = 80
 protocol = "HTTP"
 default_action { type = "redirect"
 redirect { port = "443"
 protocol = "HTTPS"
 status_code = "HTTP_301" } } }
resource "aws_lb_listener" "https" { load_balancer_arn = aws_lb.main.arn
 port = 443
 protocol = "HTTPS"
 ssl_policy = "ELBSecurityPolicy-TLS13-1-2-2021-06"
 certificate_arn = aws_acm_certificate_validation.main.certificate_arn
 default_action { type = "forward"
 target_group_arn = aws_lb_target_group.web.arn } }
resource "aws_lb_listener_rule" "api" { listener_arn = aws_lb_listener.https.arn
 priority = 10
 action { type = "forward"
 target_group_arn = aws_lb_target_group.api.arn }
 condition { path_pattern { values = ["/api/*"] } } }
resource "aws_route53_record" "origin" { zone_id = var.hosted_zone_id
 name = local.origin_name
 type = "A"
 alias { name = aws_lb.main.dns_name
 zone_id = aws_lb.main.zone_id
 evaluate_target_health = true } }

resource "aws_ecs_service" "api" {
  name = "api"
 cluster = aws_ecs_cluster.main.id
 task_definition = aws_ecs_task_definition.api.arn
 desired_count = var.api_desired_count
 launch_type = "FARGATE"
 platform_version = "LATEST"
 enable_execute_command = false
  deployment_minimum_healthy_percent = 100
 deployment_maximum_percent = 200
 health_check_grace_period_seconds = 60
  network_configuration { subnets = aws_subnet.private[*].id
 security_groups = [aws_security_group.ecs.id]
 assign_public_ip = false }
  load_balancer { target_group_arn = aws_lb_target_group.api.arn
 container_name = "api"
 container_port = 8000 }
  deployment_circuit_breaker { enable = true
 rollback = true }
  lifecycle { ignore_changes = [task_definition] }
  depends_on = [aws_lb_listener_rule.api]
  tags = local.common_tags
}
resource "aws_ecs_service" "web" {
  name = "web"
 cluster = aws_ecs_cluster.main.id
 task_definition = aws_ecs_task_definition.web.arn
 desired_count = var.web_desired_count
 launch_type = "FARGATE"
 platform_version = "LATEST"
  deployment_minimum_healthy_percent = 100
 deployment_maximum_percent = 200
 health_check_grace_period_seconds = 60
  network_configuration { subnets = aws_subnet.private[*].id
 security_groups = [aws_security_group.ecs.id]
 assign_public_ip = false }
  load_balancer { target_group_arn = aws_lb_target_group.web.arn
 container_name = "web"
 container_port = 3000 }
  deployment_circuit_breaker { enable = true
 rollback = true }
  lifecycle { ignore_changes = [task_definition] }
  depends_on = [aws_lb_listener.https]
  tags = local.common_tags
}
resource "aws_ecs_service" "worker" {
  name = "worker"
 cluster = aws_ecs_cluster.main.id
 task_definition = aws_ecs_task_definition.worker.arn
 desired_count = var.worker_desired_count
 launch_type = "FARGATE"
 platform_version = "LATEST"
  deployment_minimum_healthy_percent = 50
 deployment_maximum_percent = 200
  network_configuration { subnets = aws_subnet.private[*].id
 security_groups = [aws_security_group.ecs.id]
 assign_public_ip = false }
  deployment_circuit_breaker { enable = true
 rollback = true }
  lifecycle { ignore_changes = [task_definition] }
  tags = local.common_tags
}
resource "aws_appautoscaling_target" "service" { for_each = { api = aws_ecs_service.api.name, web = aws_ecs_service.web.name, worker = aws_ecs_service.worker.name }
 max_capacity = each.key == "worker" ? 20 : 10
 min_capacity = each.key == "worker" ? var.worker_desired_count : (each.key == "api" ? var.api_desired_count : var.web_desired_count)
 resource_id = "service/${aws_ecs_cluster.main.name}/${each.value}"
 scalable_dimension = "ecs:service:DesiredCount"
 service_namespace = "ecs" }
resource "aws_appautoscaling_policy" "cpu" { for_each = aws_appautoscaling_target.service
 name = "${local.prefix}-${each.key}-cpu"
 policy_type = "TargetTrackingScaling"
 resource_id = each.value.resource_id
 scalable_dimension = each.value.scalable_dimension
 service_namespace = each.value.service_namespace
 target_tracking_scaling_policy_configuration { target_value = 60
 predefined_metric_specification { predefined_metric_type = "ECSServiceAverageCPUUtilization" }
 scale_in_cooldown = 300
 scale_out_cooldown = 60 } }

resource "aws_wafv2_web_acl" "main" {
  name = local.prefix
 scope = "CLOUDFRONT"
 default_action { allow {} }
 visibility_config { cloudwatch_metrics_enabled = true
 metric_name = local.prefix
 sampled_requests_enabled = true }
  rule { name = "AWSManagedCommon"
 priority = 10
 override_action { none {} }
 statement { managed_rule_group_statement { name = "AWSManagedRulesCommonRuleSet"
 vendor_name = "AWS" } }
 visibility_config { cloudwatch_metrics_enabled = true
 metric_name = "common"
 sampled_requests_enabled = true } }
  rule { name = "AWSManagedKnownBadInputs"
 priority = 20
 override_action { none {} }
 statement { managed_rule_group_statement { name = "AWSManagedRulesKnownBadInputsRuleSet"
 vendor_name = "AWS" } }
 visibility_config { cloudwatch_metrics_enabled = true
 metric_name = "bad-inputs"
 sampled_requests_enabled = true } }
  rule { name = "RateLimit"
 priority = 30
 action { block {} }
 statement { rate_based_statement { limit = 2000
 aggregate_key_type = "IP" } }
 visibility_config { cloudwatch_metrics_enabled = true
 metric_name = "rate"
 sampled_requests_enabled = true } }
  tags = local.common_tags
}
resource "aws_cloudfront_cache_policy" "disabled" { name = "${local.prefix}-no-cache"
 default_ttl = 0
 max_ttl = 0
 min_ttl = 0
 parameters_in_cache_key_and_forwarded_to_origin { enable_accept_encoding_brotli = true
 enable_accept_encoding_gzip = true
 cookies_config { cookie_behavior = "none" }
 headers_config { header_behavior = "none" }
 query_strings_config { query_string_behavior = "none" } } }
resource "aws_cloudfront_origin_request_policy" "all" { name = "${local.prefix}-origin"
 cookies_config { cookie_behavior = "all" }
 headers_config { header_behavior = "allViewerAndWhitelistCloudFront"
 headers { items = ["CloudFront-Viewer-Country"] } }
 query_strings_config { query_string_behavior = "all" } }
resource "aws_cloudfront_distribution" "main" {
  enabled = true
 aliases = [var.domain_name]
 web_acl_id = aws_wafv2_web_acl.main.arn
 price_class = "PriceClass_100"
 http_version = "http2and3"
 is_ipv6_enabled = true
  origin { domain_name = local.origin_name
 origin_id = "alb"
 custom_origin_config { http_port = 80
 https_port = 443
 origin_protocol_policy = "https-only"
 origin_ssl_protocols = ["TLSv1.2"] } }
  default_cache_behavior { target_origin_id = "alb"
 viewer_protocol_policy = "redirect-to-https"
 allowed_methods = ["DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT"]
 cached_methods = ["GET", "HEAD"]
 cache_policy_id = aws_cloudfront_cache_policy.disabled.id
 origin_request_policy_id = aws_cloudfront_origin_request_policy.all.id
 compress = true }
  viewer_certificate { acm_certificate_arn = aws_acm_certificate_validation.main.certificate_arn
 ssl_support_method = "sni-only"
 minimum_protocol_version = "TLSv1.2_2021" }
  restrictions { geo_restriction { restriction_type = "none" } }
  logging_config { bucket = aws_s3_bucket.logs.bucket_domain_name
 prefix = "cloudfront/"
 include_cookies = false }
  depends_on = [aws_route53_record.origin]
  tags = local.common_tags
}
resource "aws_route53_record" "app" { zone_id = var.hosted_zone_id
 name = var.domain_name
 type = "A"
 alias { name = aws_cloudfront_distribution.main.domain_name
 zone_id = aws_cloudfront_distribution.main.hosted_zone_id
 evaluate_target_health = false } }
resource "aws_route53_record" "app_ipv6" { zone_id = var.hosted_zone_id
 name = var.domain_name
 type = "AAAA"
 alias { name = aws_cloudfront_distribution.main.domain_name
 zone_id = aws_cloudfront_distribution.main.hosted_zone_id
 evaluate_target_health = false } }

resource "aws_cloudwatch_metric_alarm" "api_5xx" { alarm_name = "${local.prefix}-api-5xx"
 comparison_operator = "GreaterThanThreshold"
 evaluation_periods = 2
 metric_name = "HTTPCode_Target_5XX_Count"
 namespace = "AWS/ApplicationELB"
 period = 60
 statistic = "Sum"
 threshold = 5
 treat_missing_data = "notBreaching"
 dimensions = { LoadBalancer = aws_lb.main.arn_suffix, TargetGroup = aws_lb_target_group.api.arn_suffix }
 alarm_actions = var.alarm_email == "" ? [] : [aws_sns_topic.alarms[0].arn]
 tags = local.common_tags }
resource "aws_cloudwatch_metric_alarm" "dlq" { for_each = aws_sqs_queue.dlq
 alarm_name = "${local.prefix}-${each.key}-dlq"
 comparison_operator = "GreaterThanThreshold"
 evaluation_periods = 1
 metric_name = "ApproximateNumberOfMessagesVisible"
 namespace = "AWS/SQS"
 period = 60
 statistic = "Maximum"
 threshold = 0
 treat_missing_data = "notBreaching"
 dimensions = { QueueName = each.value.name }
 alarm_actions = var.alarm_email == "" ? [] : [aws_sns_topic.alarms[0].arn]
 tags = local.common_tags }
resource "aws_sns_topic" "alarms" { count = var.alarm_email == "" ? 0 : 1
 name = "${local.prefix}-alarms"
 kms_master_key_id = aws_kms_key.main.id
 tags = local.common_tags }
resource "aws_sns_topic_subscription" "email" { count = var.alarm_email == "" ? 0 : 1
 topic_arn = aws_sns_topic.alarms[0].arn
 protocol = "email"
 endpoint = var.alarm_email }

resource "aws_backup_vault" "main" { name = local.prefix
 kms_key_arn = aws_kms_key.main.arn
 tags = local.common_tags }
resource "aws_backup_plan" "main" { name = local.prefix
 rule { rule_name = "daily"
 target_vault_name = aws_backup_vault.main.name
 schedule = "cron(0 5 * * ? *)"
 start_window = 60
 completion_window = 360
 lifecycle { delete_after = var.environment == "prod" ? 35 : 7 } } 
 tags = local.common_tags }
resource "aws_iam_role" "backup" { name = "${local.prefix}-backup"
 assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "backup.amazonaws.com" }, Action = "sts:AssumeRole" }] })
 tags = local.common_tags }
resource "aws_iam_role_policy_attachment" "backup" { role = aws_iam_role.backup.name
 policy_arn = "arn:aws:iam::aws:policy/service-role/AWSBackupServiceRolePolicyForBackup" }
resource "aws_backup_selection" "main" { name = local.prefix
 plan_id = aws_backup_plan.main.id
 iam_role_arn = aws_iam_role.backup.arn
 resources = [aws_db_instance.main.arn, aws_s3_bucket.artifacts.arn] }
resource "aws_budgets_budget" "monthly" { name = "${local.prefix}-monthly"
 budget_type = "COST"
 limit_amount = tostring(var.monthly_budget_usd)
 limit_unit = "USD"
 time_unit = "MONTHLY"
 cost_filter { name = "TagKeyValue"
 values = ["user:Environment$${var.environment}"] } }

resource "aws_cloudwatch_event_rule" "sync" { name = "${local.prefix}-source-sync"
 schedule_expression = "rate(1 hour)"
 state = "ENABLED"
 tags = local.common_tags }
resource "aws_cloudwatch_event_target" "sync" { rule = aws_cloudwatch_event_rule.sync.name
 arn = aws_sqs_queue.main["ingestion"].arn
 input = jsonencode({ schema_version = 1, event_type = "source.sync_due" }) }
data "aws_iam_policy_document" "sqs_eventbridge" { statement { actions = ["sqs:SendMessage"]
 resources = [aws_sqs_queue.main["ingestion"].arn]
 principals { type = "Service"
 identifiers = ["events.amazonaws.com"] }
 condition { test = "ArnEquals"
 variable = "aws:SourceArn"
 values = [aws_cloudwatch_event_rule.sync.arn] } } }
resource "aws_sqs_queue_policy" "eventbridge" { queue_url = aws_sqs_queue.main["ingestion"].url
 policy = data.aws_iam_policy_document.sqs_eventbridge.json }
