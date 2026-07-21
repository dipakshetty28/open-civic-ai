from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REQUIRED = {"ci.yml", "build.yml", "deploy-dev.yml", "promote-stage.yml", "promote-prod.yml"}


def main() -> None:
    root = Path(".github/workflows")
    present = {path.name for path in root.glob("*.yml")}
    missing = REQUIRED - present
    if missing:
        raise SystemExit("Missing required workflows: " + ", ".join(sorted(missing)))
    for path in sorted(root.glob("*.yml")):
        data: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "jobs" not in data:
            raise SystemExit(f"{path} is not a valid GitHub Actions workflow")
        serialized = path.read_text(encoding="utf-8")
        if (
            "aws-access-key-id" in serialized.lower()
            or "aws-secret-access-key" in serialized.lower()
        ):
            raise SystemExit(f"{path} contains a static AWS credential input")
    print(f"Validated {len(list(root.glob('*.yml')))} GitHub Actions workflows.")


if __name__ == "__main__":
    main()
