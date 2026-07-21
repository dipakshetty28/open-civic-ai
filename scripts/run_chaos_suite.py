from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

SAFE_SCENARIOS = [
    "worker_restart",
    "redis_unavailable",
    "opensearch_unavailable",
]


def run(*args: str) -> None:
    subprocess.run(args, check=True)  # noqa: S603


def execute_local_safe() -> list[dict[str, str]]:
    evidence: list[dict[str, str]] = []
    for service in ("worker", "redis", "opensearch"):
        run("docker", "compose", "stop", service)
        time.sleep(2)
        run("docker", "compose", "start", service)
        run("docker", "compose", "ps", service)
        evidence.append({"service": service, "result": "stop/start completed"})
    return evidence


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=["local-safe"], required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    checks = {
        "production_target_absent": "production-chaos" not in compose,
        "worker_defined": "worker:" in compose,
        "queues_have_dlq": "open-civic-ingestion-dlq"
        in Path("docker/localstack/init.sh").read_text(encoding="utf-8"),
        "sandbox_has_no_network": "network_mode: none" in compose,
    }
    if not all(checks.values()):
        raise SystemExit("Local chaos preconditions failed")
    evidence = execute_local_safe() if args.execute else []
    report = {
        "profile": args.profile,
        "executed": args.execute,
        "scenarios": SAFE_SCENARIOS,
        "checks": checks,
        "evidence": evidence,
    }
    Path("reports").mkdir(exist_ok=True)
    Path("reports/chaos-local-safe.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
