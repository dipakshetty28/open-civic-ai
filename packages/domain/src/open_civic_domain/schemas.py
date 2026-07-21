from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field

from .enums import JobState, Role, SourceType, WorkflowState


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProblemDetails(APIModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str
    instance: str | None = None
    correlation_id: str | None = None
    errors: list[dict[str, Any]] = Field(default_factory=list)


class Principal(APIModel):
    subject: str
    email: str | None = None
    token_type: Literal["oidc", "api_key", "development"]
    scopes: list[str] = Field(default_factory=list)


class WorkspaceCreate(APIModel):
    name: str = Field(min_length=2, max_length=200)
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,98}[a-z0-9]$")


class WorkspaceRead(APIModel):
    id: uuid.UUID
    name: str
    slug: str
    status: str
    role: Role | None = None


class SourceCreate(APIModel):
    name: str = Field(min_length=2, max_length=200)
    source_type: SourceType
    base_url: AnyHttpUrl | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    secret_reference: str | None = None
    sync_policy: dict[str, Any] = Field(default_factory=dict)


class SourceUpdate(APIModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    base_url: AnyHttpUrl | None = None
    config: dict[str, Any] | None = None
    secret_reference: str | None = None
    enabled: bool | None = None
    sync_policy: dict[str, Any] | None = None
    version: int


class SourceRead(APIModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    source_type: SourceType
    base_url: str | None
    config: dict[str, Any]
    enabled: bool
    health_status: str
    last_checked_at: datetime | None
    sync_policy: dict[str, Any]
    version: int


class ConnectionTestResult(APIModel):
    healthy: bool
    latency_ms: int
    capabilities: dict[str, Any]
    detail: str


class DiscoveredDataset(APIModel):
    external_id: str
    title: str
    description: str | None = None
    modified_at: datetime | None = None
    license: str | None = None
    source_url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetRead(APIModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    source_id: uuid.UUID
    external_id: str
    title: str
    description: str | None
    metadata_json: dict[str, Any]
    active_version_id: uuid.UUID | None
    published: bool
    created_at: datetime
    updated_at: datetime


class IngestionRequest(APIModel):
    external_dataset_id: str = Field(min_length=1, max_length=512)
    idempotency_key: str = Field(min_length=8, max_length=255)
    options: dict[str, Any] = Field(default_factory=dict)


class JobRead(APIModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    source_id: uuid.UUID
    external_dataset_id: str
    state: JobState
    progress: int
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class SearchRequest(APIModel):
    query: str = Field(min_length=1, max_length=2000)
    dataset_ids: list[uuid.UUID] = Field(default_factory=list)
    source_ids: list[uuid.UUID] = Field(default_factory=list)
    limit: int = Field(default=10, ge=1, le=50)
    include_debug: bool = False


class CitationRead(APIModel):
    citation_id: str
    search_document_id: uuid.UUID
    dataset_id: uuid.UUID
    dataset_version_id: uuid.UUID
    title: str
    source_url: str | None
    excerpt: str
    score: float
    row_context: dict[str, Any]


class SearchResult(APIModel):
    query: str
    results: list[CitationRead]
    total: int
    retrieval_version: str
    debug: dict[str, Any] | None = None


class QuestionRequest(APIModel):
    question: str = Field(min_length=3, max_length=4000)
    dataset_ids: list[uuid.UUID] = Field(default_factory=list)
    max_evidence: int = Field(default=8, ge=1, le=20)


class AnswerRead(APIModel):
    answer_id: uuid.UUID
    status: Literal["answered", "no_answer", "clarification_needed", "unsupported"]
    text: str
    confidence: float
    citations: list[CitationRead]
    model_provider: str
    model_name: str
    prompt_version: str
    cost_usd: float
    latency_ms: int


class SQLValidationRequest(APIModel):
    sql: str = Field(min_length=1, max_length=20_000)
    allowed_relations: list[str] = Field(min_length=1)
    max_rows: int = Field(default=1000, ge=1, le=10_000)


class SQLValidationResult(APIModel):
    valid: bool
    normalized_sql: str | None = None
    referenced_relations: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)


class ResearchWorkflowCreate(APIModel):
    objective: str = Field(min_length=5, max_length=8000)
    require_analysis_approval: bool = True


class ResearchWorkflowRead(APIModel):
    id: uuid.UUID
    objective: str
    state: WorkflowState
    step_count: int
    tool_call_count: int
    state_json: dict[str, Any]
    approval_required: bool
    approval_expires_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ApiKeyCreate(APIModel):
    name: str = Field(min_length=2, max_length=200)
    scopes: list[str] = Field(min_length=1)
    all_sources: bool = True
    source_ids: list[uuid.UUID] = Field(default_factory=list)
    expires_at: datetime | None = None


class ApiKeyCreated(APIModel):
    id: uuid.UUID
    name: str
    prefix: str
    plaintext: str
    scopes: list[str]
    all_sources: bool
    source_ids: list[uuid.UUID]
    expires_at: datetime | None


class FeedbackCreate(APIModel):
    answer_id: uuid.UUID | None = None
    rating: int = Field(ge=-1, le=1)
    comment: str | None = Field(default=None, max_length=4000)
