from __future__ import annotations

import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["local", "test", "dev", "stage", "prod"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="OPEN_CIVIC_",
        case_sensitive=False,
        extra="ignore",
    )

    environment: Environment = "local"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    public_base_url: str = "http://localhost:3000"

    database_url: str | None = "sqlite+aiosqlite:///./.data/open_civic_ai.db"
    database_host: str | None = None
    database_port: int = 5432
    database_name: str = "open_civic"
    database_user: str | None = None
    database_password: SecretStr | None = None
    database_echo: bool = False

    auth_mode: Literal["development", "cognito"] = "development"
    dev_token: SecretStr = SecretStr("dev-admin")
    dev_subject: str = "local-admin"
    dev_email: str = "admin@local.open-civic-ai.test"
    cognito_issuer: str | None = None
    cognito_audience: str | None = None
    cognito_region: str = "us-east-1"

    secret_backend: Literal["local", "secretsmanager"] = "local"
    local_secret_dir: str = ".data/secrets"
    secrets_region: str = "us-east-1"
    secrets_endpoint_url: str | None = None

    object_store_backend: Literal["local", "s3"] = "local"
    local_artifact_dir: str = ".data/artifacts"
    s3_bucket: str = "open-civic-ai-local"
    s3_endpoint_url: str | None = None
    s3_region: str = "us-east-1"

    queue_backend: Literal["memory", "sqs"] = "memory"
    sqs_endpoint_url: str | None = None
    sqs_queue_url: str | None = None
    redis_url: str = "redis://localhost:6379/0"

    opensearch_url: str | None = None
    opensearch_index_prefix: str = "open-civic"

    model_provider: Literal["local", "bedrock", "openai"] = "local"
    model_name: str = "deterministic-local-v1"
    embedding_provider: Literal["local", "bedrock", "openai"] = "local"
    embedding_model: str = "hash-embedding-v1"
    embedding_dimensions: int = 256
    bedrock_region: str = "us-east-1"
    openai_api_key: SecretStr | None = None

    max_upload_bytes: int = 100 * 1024 * 1024
    max_decompressed_bytes: int = 512 * 1024 * 1024
    connector_timeout_seconds: float = 30.0
    model_timeout_seconds: float = 45.0
    max_model_cost_usd_per_request: float = 1.0
    max_agent_steps: int = 12
    max_agent_tool_calls: int = 20
    allowed_egress_hosts: list[str] = Field(default_factory=list)
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    otel_exporter_otlp_endpoint: str | None = None

    request_body_limit_bytes: int = 2 * 1024 * 1024
    rate_limit_per_minute: int = 120

    @field_validator("allowed_egress_hosts", "cors_origins", mode="before")
    @classmethod
    def split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            if not value:
                return []
            if value.startswith("["):
                return json.loads(value)
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def validate_environment_boundaries(self) -> "Settings":
        if self.database_host and self.database_user and self.database_password:
            from urllib.parse import quote_plus

            password = quote_plus(self.database_password.get_secret_value())
            self.database_url = (
                f"postgresql+asyncpg://{quote_plus(self.database_user)}:{password}@"
                f"{self.database_host}:{self.database_port}/{quote_plus(self.database_name)}"
            )
        production_like = self.environment in {"stage", "prod"}
        if production_like:
            problems: list[str] = []
            if self.auth_mode != "cognito":
                problems.append("auth_mode must be cognito")
            if self.secret_backend != "secretsmanager":
                problems.append("secret_backend must be secretsmanager")
            if self.object_store_backend != "s3":
                problems.append("object_store_backend must be s3")
            if self.queue_backend != "sqs":
                problems.append("queue_backend must be sqs")
            if self.model_provider == "local" or self.embedding_provider == "local":
                problems.append("local model providers are forbidden")
            if not self.opensearch_url:
                problems.append("opensearch_url is required")
            if not self.cognito_issuer or not self.cognito_audience:
                problems.append("Cognito issuer and audience are required")
            if not self.database_url or self.database_url.startswith("sqlite"):
                problems.append("A PostgreSQL database configuration is required")
            if self.s3_endpoint_url:
                problems.append("custom S3 endpoint is forbidden")
            if self.sqs_endpoint_url:
                problems.append("custom SQS endpoint is forbidden")
            if self.secrets_endpoint_url:
                problems.append("custom Secrets Manager endpoint is forbidden")
            if problems:
                raise ValueError("Invalid production configuration: " + "; ".join(problems))
        if self.auth_mode == "cognito" and (not self.cognito_issuer or not self.cognito_audience):
            raise ValueError("Cognito issuer and audience are required for cognito auth")
        if self.queue_backend == "sqs" and not self.sqs_queue_url:
            raise ValueError("sqs_queue_url is required for SQS")
        if self.embedding_dimensions <= 0:
            raise ValueError("embedding_dimensions must be positive")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def validate_cli() -> None:
    settings = get_settings()
    safe = settings.model_dump(exclude={"dev_token", "openai_api_key"}, mode="json")
    print(json.dumps(safe, indent=2, sort_keys=True))
    print("Configuration is valid.")
