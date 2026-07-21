from __future__ import annotations

import hashlib
import hmac
import importlib
import json
import os
import sys
from pathlib import Path
from typing import Any, Protocol, cast


class SandboxError(RuntimeError):
    pass


class _ResourceModule(Protocol):
    RLIMIT_CPU: int
    RLIMIT_AS: int
    RLIMIT_FSIZE: int
    RLIMIT_NOFILE: int

    def setrlimit(
        self,
        resource_type: int,
        limits: tuple[int, int],
    ) -> None: ...


def verify_manifest(payload: bytes, signature: str, secret: str) -> dict[str, Any]:
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise SandboxError("manifest signature is invalid")
    manifest = cast(dict[str, Any], json.loads(payload))
    if manifest.get("version") != 1:
        raise SandboxError("unsupported manifest version")
    return manifest


def apply_limits(cpu_seconds: int, memory_mb: int, output_mb: int) -> None:
    # Local verification can run on Windows, while the sandbox runtime is Linux.
    # Import resource dynamically so Windows does not load a Unix-only module.
    if os.name != "posix":
        return

    resource_module = cast(
        _ResourceModule,
        importlib.import_module("resource"),
    )

    memory_bytes = memory_mb * 1024 * 1024
    output_bytes = output_mb * 1024 * 1024

    resource_module.setrlimit(
        resource_module.RLIMIT_CPU,
        (cpu_seconds, cpu_seconds),
    )
    resource_module.setrlimit(
        resource_module.RLIMIT_AS,
        (memory_bytes, memory_bytes),
    )
    resource_module.setrlimit(
        resource_module.RLIMIT_FSIZE,
        (output_bytes, output_bytes),
    )
    resource_module.setrlimit(
        resource_module.RLIMIT_NOFILE,
        (64, 64),
    )


def execute(manifest: dict[str, Any]) -> dict[str, Any]:
    operation = manifest.get("operation")
    raw_rows = manifest.get("rows", [])
    rows: list[Any] = raw_rows if isinstance(raw_rows, list) else []
    if not isinstance(rows, list) or len(rows) > 100_000:
        raise SandboxError("row input exceeds sandbox limit")
    field = manifest.get("field")
    values: list[float] = []
    if isinstance(field, str):
        for row in rows:
            if not isinstance(row, dict):
                continue
            value = row.get(field)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                values.append(float(value))
    result: int | float | None
    if operation == "sum":
        result = sum(values)
    elif operation == "average":
        result = sum(values) / len(values) if values else None
    elif operation == "count":
        result = len(rows)
    elif operation == "min":
        result = min(values) if values else None
    elif operation == "max":
        result = max(values) if values else None
    else:
        raise SandboxError("operation is not allowlisted")
    return {
        "version": 1,
        "operation": operation,
        "field": field,
        "result": result,
        "row_count": len(rows),
    }


def run() -> None:
    manifest_path = Path(os.environ.get("SANDBOX_MANIFEST", "/input/manifest.json"))
    signature = os.environ.get("SANDBOX_SIGNATURE", "")
    secret = os.environ.get("SANDBOX_SIGNING_SECRET", "")
    if not secret:
        raise SandboxError("signing secret is required")
    payload = manifest_path.read_bytes()
    manifest = verify_manifest(payload, signature, secret)
    limits = manifest.get("limits", {})
    apply_limits(
        int(limits.get("cpu_seconds", 10)),
        int(limits.get("memory_mb", 256)),
        int(limits.get("output_mb", 10)),
    )
    output = execute(manifest)
    json.dump(output, sys.stdout, separators=(",", ":"), sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    run()
