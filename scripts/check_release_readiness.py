from __future__ import annotations

import json
from pathlib import Path

SCANNED = [Path("apps"), Path("packages"), Path("infra"), Path("migrations"), Path("uv.lock")]
FORBIDDEN = (
    "TODO",
    "FIXME",
    'NotImplementedError("production',
    "changeme-in-production",
    "packages.applied-caas-gateway1.internal.api.openai.org",
)


def main() -> None:
    findings: list[str] = []
    for root in SCANNED:
        paths = [root] if root.is_file() else root.rglob("*")
        for path in paths:
            if not path.is_file() or any(
                part in {"node_modules", ".next", "__pycache__"} for part in path.parts
            ):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for marker in FORBIDDEN:
                if marker in text:
                    findings.append(f"{path}: contains {marker}")
    required_docs = [
        "docs/deployment.md",
        "docs/operations-handbook.md",
        "docs/threat-model.md",
        "docs/disaster-recovery.md",
        "docs/release-checklist.md",
        "docs/coverage-matrix.md",
    ]
    for item in required_docs:
        if not Path(item).exists():
            findings.append(f"missing {item}")
    result = {"status": "passed" if not findings else "failed", "findings": findings}
    Path("reports").mkdir(exist_ok=True)
    Path("reports/release-readiness.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    if findings:
        raise SystemExit("\n".join(findings))
    print("Repository release-readiness static checks passed.")


if __name__ == "__main__":
    main()
