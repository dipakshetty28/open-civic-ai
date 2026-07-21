from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    citation_id: str
    title: str
    text: str
    source_url: str | None = None


class Claim(BaseModel):
    text: str
    citation_ids: list[str] = Field(default_factory=list)


class AnswerOutput(BaseModel):
    status: Literal["answered", "no_answer", "clarification_needed", "unsupported"]
    answer: str
    claims: list[Claim] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class ModelUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    provider_request_id: str | None = None


class ModelResponse(BaseModel):
    output: AnswerOutput
    usage: ModelUsage
    provider: str
    model: str
    prompt_version: str
    raw_metadata: dict[str, Any] = Field(default_factory=dict)
