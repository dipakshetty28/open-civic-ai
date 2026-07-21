from __future__ import annotations

import asyncio
import hashlib
import json
import math
import time
from abc import ABC, abstractmethod
from typing import Any

import boto3
from open_civic_domain.config import Settings
from openai import AsyncOpenAI

from .prompts import ANSWER_PROMPT
from .types import AnswerOutput, Claim, Evidence, ModelResponse, ModelUsage


class ModelGatewayError(RuntimeError):
    pass


class ModelGateway(ABC):
    provider: str
    model: str

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    @abstractmethod
    async def answer(self, question: str, evidence: list[Evidence]) -> ModelResponse:
        raise NotImplementedError


class LocalDeterministicGateway(ModelGateway):
    provider = "local"

    def __init__(self, dimensions: int = 256) -> None:
        self.model = "deterministic-local-v1"
        self.dimensions = dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = [0.0] * self.dimensions
            for token in text.lower().split():
                digest = hashlib.sha256(token.encode()).digest()
                index = int.from_bytes(digest[:4], "big") % self.dimensions
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vector[index] += sign
            norm = math.sqrt(sum(value * value for value in vector)) or 1.0
            vectors.append([value / norm for value in vector])
        return vectors

    async def answer(self, question: str, evidence: list[Evidence]) -> ModelResponse:
        started = time.perf_counter()
        if not evidence:
            output = AnswerOutput(
                status="no_answer",
                answer="I could not find authorized evidence that supports an answer.",
                confidence=0.0,
            )
        else:
            selected = evidence[: min(3, len(evidence))]
            sentences = []
            claims = []
            for item in selected:
                excerpt = " ".join(item.text.split())[:320]
                sentences.append(f"{excerpt} [{item.citation_id}]")
                claims.append(Claim(text=excerpt, citation_ids=[item.citation_id]))
            output = AnswerOutput(
                status="answered",
                answer="Based on the available public-data evidence: " + " ".join(sentences),
                claims=claims,
                confidence=min(0.9, 0.55 + len(selected) * 0.1),
            )
        return ModelResponse(
            output=output,
            usage=ModelUsage(latency_ms=int((time.perf_counter() - started) * 1000)),
            provider=self.provider,
            model=self.model,
            prompt_version=ANSWER_PROMPT.version,
        )


class OpenAIGateway(ModelGateway):
    provider = "openai"

    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required")
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key.get_secret_value(),
            timeout=settings.model_timeout_seconds,
            max_retries=2,
        )
        self.model = settings.model_name
        self.embedding_model = settings.embedding_model
        self.dimensions = settings.embedding_dimensions

    async def embed(self, texts: list[str]) -> list[list[float]]:
        response = await self.client.embeddings.create(
            model=self.embedding_model,
            input=texts,
            dimensions=self.dimensions,
        )
        return [item.embedding for item in response.data]

    async def answer(self, question: str, evidence: list[Evidence]) -> ModelResponse:
        started = time.perf_counter()
        payload = json.dumps([item.model_dump() for item in evidence], ensure_ascii=False)
        response = await self.client.responses.parse(
            model=self.model,
            input=[
                {"role": "system", "content": ANSWER_PROMPT.system},
                {"role": "user", "content": f"Question:\n{question}\n\nEvidence JSON:\n{payload}"},
            ],
            text_format=AnswerOutput,
        )
        if response.output_parsed is None:
            raise ModelGatewayError("OpenAI returned no structured output")
        usage = response.usage
        return ModelResponse(
            output=response.output_parsed,
            usage=ModelUsage(
                input_tokens=getattr(usage, "input_tokens", 0) if usage else 0,
                output_tokens=getattr(usage, "output_tokens", 0) if usage else 0,
                latency_ms=int((time.perf_counter() - started) * 1000),
                provider_request_id=response.id,
            ),
            provider=self.provider,
            model=self.model,
            prompt_version=ANSWER_PROMPT.version,
        )


class BedrockGateway(ModelGateway):
    provider = "bedrock"

    def __init__(self, settings: Settings) -> None:
        self.client = boto3.client("bedrock-runtime", region_name=settings.bedrock_region)
        self.model = settings.model_name
        self.embedding_model = settings.embedding_model
        self.dimensions = settings.embedding_dimensions
        self.timeout = settings.model_timeout_seconds

    async def embed(self, texts: list[str]) -> list[list[float]]:
        async def one(text: str) -> list[float]:
            body = json.dumps({"inputText": text, "dimensions": self.dimensions, "normalize": True})
            response = await asyncio.to_thread(
                self.client.invoke_model,
                modelId=self.embedding_model,
                body=body,
                contentType="application/json",
                accept="application/json",
            )
            payload = json.loads(response["body"].read())
            return list(payload["embedding"])

        return await asyncio.gather(*(one(text) for text in texts))

    async def answer(self, question: str, evidence: list[Evidence]) -> ModelResponse:
        started = time.perf_counter()
        tool_schema: dict[str, Any] = AnswerOutput.model_json_schema()
        prompt = f"Question:\n{question}\n\nEvidence JSON:\n{json.dumps([e.model_dump() for e in evidence])}"

        def invoke() -> Any:
            return self.client.converse(
                modelId=self.model,
                system=[
                    {
                        "text": ANSWER_PROMPT.system
                        + " Return strict JSON matching this schema: "
                        + json.dumps(tool_schema)
                    }
                ],
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={"maxTokens": 1800, "temperature": 0},
            )

        response = await asyncio.wait_for(asyncio.to_thread(invoke), timeout=self.timeout)
        text = response["output"]["message"]["content"][0]["text"]
        output = AnswerOutput.model_validate_json(text)
        usage = response.get("usage", {})
        return ModelResponse(
            output=output,
            usage=ModelUsage(
                input_tokens=int(usage.get("inputTokens", 0)),
                output_tokens=int(usage.get("outputTokens", 0)),
                latency_ms=int((time.perf_counter() - started) * 1000),
                provider_request_id=response.get("ResponseMetadata", {}).get("RequestId"),
            ),
            provider=self.provider,
            model=self.model,
            prompt_version=ANSWER_PROMPT.version,
        )


def build_model_gateway(settings: Settings) -> ModelGateway:
    if settings.model_provider == "openai":
        return OpenAIGateway(settings)
    if settings.model_provider == "bedrock":
        return BedrockGateway(settings)
    return LocalDeterministicGateway(settings.embedding_dimensions)
