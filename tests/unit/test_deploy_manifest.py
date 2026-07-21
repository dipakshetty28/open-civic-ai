from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def test_deploy_script_dry_run(tmp_path: Path) -> None:
    manifest = tmp_path / "release.json"
    manifest.write_text(
        json.dumps(
            {
                "git_sha": "abc123",
                "images": {
                    "api": "example/api@sha256:a",
                    "web": "example/web@sha256:b",
                    "worker": "example/worker@sha256:c",
                },
            }
        ),
        encoding="utf-8",
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "scripts/deploy_ecs.py", "--manifest", str(manifest), "--dry-run"],
        cwd=Path(__file__).parents[2],
        env={**os.environ},
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["services"]["api"]["image"].endswith("sha256:a")
