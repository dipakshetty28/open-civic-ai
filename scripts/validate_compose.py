from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import yaml

REQUIRED_SERVICES = {
    "postgres",
    "redis",
    "opensearch",
    "localstack",
    "otel-collector",
    "migrate",
    "api",
    "worker",
    "web",
    "sandbox-runner",
}


def _as_dict(value: object, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SystemExit(f"{name} must be a mapping")
    return cast(dict[str, Any], value)


def main() -> None:
    document = _as_dict(
        yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8")), "compose"
    )
    services = _as_dict(document.get("services"), "services")
    missing = sorted(REQUIRED_SERVICES - services.keys())
    if missing:
        raise SystemExit("Missing Compose services: " + ", ".join(missing))

    for service_name in ("api", "worker", "web", "sandbox-runner"):
        service = _as_dict(services[service_name], service_name)
        if service.get("read_only") is not True:
            raise SystemExit(f"{service_name} must use a read-only root filesystem")
        if "ALL" not in service.get("cap_drop", []):
            raise SystemExit(f"{service_name} must drop all Linux capabilities")
        if "no-new-privileges:true" not in service.get("security_opt", []):
            raise SystemExit(f"{service_name} must set no-new-privileges")

    sandbox = _as_dict(services["sandbox-runner"], "sandbox-runner")
    if sandbox.get("network_mode") != "none":
        raise SystemExit("sandbox-runner must have network_mode: none")

    migrate = _as_dict(services["migrate"], "migrate")
    if migrate.get("restart") != "no":
        raise SystemExit("migrate must be a one-shot service")

    backend = _as_dict(
        _as_dict(document.get("networks"), "networks").get("backend"), "backend network"
    )
    if backend.get("internal") is not True:
        raise SystemExit("backend network must be internal")
    print("Docker Compose structural security checks passed.")


if __name__ == "__main__":
    main()
