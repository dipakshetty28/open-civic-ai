from __future__ import annotations

import argparse
import asyncio
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from open_civic_model_gateway.gateway import LocalDeterministicGateway
from open_civic_model_gateway.types import Evidence
from open_civic_retrieval.citations import verify_claim_citations


@dataclass(frozen=True)
class EvaluationReport:
    suite: str
    status: str
    checks: dict[str, bool]
    latency_ms: int
    provider: str
    model: str
    prompt_version: str
    dataset_version: str = "offline-eval-v1"


async def evaluate(suite: str) -> EvaluationReport:
    started = time.perf_counter()
    gateway = LocalDeterministicGateway(64)
    vectors = await gateway.embed(["flood risk county", "public transit ridership"])
    answer = await gateway.answer(
        "What evidence is available?",
        [Evidence(citation_id="c1", title="Fixture", text="Verified civic evidence")],
    )
    checks = {
        "embedding_dimensions": len(vectors) == 2 and all(len(row) == 64 for row in vectors),
        "structured_answer": answer.output.status == "answered",
        "citations_present": bool(answer.output.claims[0].citation_ids),
        "abstains_without_evidence": (await gateway.answer("unsupported", [])).output.status
        == "no_answer",
    }
    if suite in {"security", "release"}:
        checks.update(
            {
                "unknown_citation_rejected": not verify_claim_citations(["fake"], []),
                "model_is_offline": gateway.provider == "local",
                "no_external_cost": answer.usage.cost_usd == 0,
            }
        )
    status = "passed" if all(checks.values()) else "failed"
    return EvaluationReport(
        suite=suite,
        status=status,
        checks=checks,
        latency_ms=int((time.perf_counter() - started) * 1000),
        provider=gateway.provider,
        model=gateway.model,
        prompt_version=answer.prompt_version,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["smoke", "security", "release"], default="smoke")
    parser.add_argument("--offline", action="store_true", help="Required safety acknowledgement")
    parser.add_argument("--output", default="reports/evaluation-latest.json")
    args = parser.parse_args()
    if not args.offline:
        raise SystemExit(
            "This runner requires --offline; live model evaluations use a reviewed environment."
        )
    report = asyncio.run(evaluate(args.suite))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(asdict(report), indent=2, sort_keys=True), encoding="utf-8")
    print(output.read_text(encoding="utf-8"))
    if report.status != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
