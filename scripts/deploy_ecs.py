from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
from typing import Any, cast

import boto3

REGISTER_FIELDS = {
    "family",
    "taskRoleArn",
    "executionRoleArn",
    "networkMode",
    "containerDefinitions",
    "volumes",
    "placementConstraints",
    "requiresCompatibilities",
    "cpu",
    "memory",
    "runtimePlatform",
    "ephemeralStorage",
    "ipcMode",
    "pidMode",
    "proxyConfiguration",
    "inferenceAccelerators",
}


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Missing required environment variable: {name}")
    return value


def _read_manifest(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("images"), dict):
        raise SystemExit("Release manifest must contain an images object")
    return cast(dict[str, Any], value)


def _replace_image(
    task_definition: dict[str, Any], container_name: str, image: str
) -> dict[str, Any]:
    request = {
        key: copy.deepcopy(value)
        for key, value in task_definition.items()
        if key in REGISTER_FIELDS
    }
    containers = request.get("containerDefinitions", [])
    matched = False
    for container in containers:
        if container.get("name") == container_name:
            container["image"] = image
            matched = True
    if not matched:
        raise SystemExit(
            f"Container {container_name!r} not found in {task_definition.get('family')}"
        )
    request["tags"] = [{"key": "ReleaseImage", "value": image[:256]}]
    return request


def _network_configuration() -> dict[str, Any]:
    subnets = [item for item in _required("ECS_SUBNET_IDS").split(",") if item]
    security_groups = [item for item in _required("ECS_SECURITY_GROUP_IDS").split(",") if item]
    return {
        "awsvpcConfiguration": {
            "subnets": subnets,
            "securityGroups": security_groups,
            "assignPublicIp": "DISABLED",
        }
    }


def _wait_task(ecs: Any, cluster: str, task_arn: str) -> None:
    ecs.get_waiter("tasks_stopped").wait(cluster=cluster, tasks=[task_arn])
    task = ecs.describe_tasks(cluster=cluster, tasks=[task_arn])["tasks"][0]
    failures = [
        f"{container.get('name')}: {container.get('exitCode')} {container.get('reason', '')}"
        for container in task.get("containers", [])
        if container.get("exitCode", 1) != 0
    ]
    if failures:
        raise SystemExit("Migration task failed: " + "; ".join(failures))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Register immutable ECS task revisions and deploy services"
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    manifest = _read_manifest(args.manifest)
    images = cast(dict[str, str], manifest["images"])
    required_images = {"api", "web", "worker"}
    missing = sorted(required_images - images.keys())
    if missing:
        raise SystemExit("Manifest is missing images: " + ", ".join(missing))

    plan = {
        "cluster": os.environ.get("ECS_CLUSTER", "dry-run-cluster"),
        "services": {
            name: {
                "family": os.environ.get(f"ECS_{name.upper()}_TASK_FAMILY", f"dry-run-{name}"),
                "service": os.environ.get(f"ECS_{name.upper()}_SERVICE", f"dry-run-{name}"),
                "image": images[name],
            }
            for name in ("api", "web", "worker")
        },
        "migration_family": os.environ.get("ECS_MIGRATION_TASK_FAMILY", "dry-run-migration"),
    }
    if args.dry_run:
        print(json.dumps(plan, indent=2, sort_keys=True))
        return

    cluster = _required("ECS_CLUSTER")
    ecs = boto3.client("ecs")
    registered: dict[str, str] = {}
    for name in ("api", "web", "worker"):
        family = _required(f"ECS_{name.upper()}_TASK_FAMILY")
        current = ecs.describe_task_definition(taskDefinition=family, include=["TAGS"])[
            "taskDefinition"
        ]
        request = _replace_image(current, name, images[name])
        registered[name] = ecs.register_task_definition(**request)["taskDefinition"][
            "taskDefinitionArn"
        ]

    migration_family = _required("ECS_MIGRATION_TASK_FAMILY")
    migration_current = ecs.describe_task_definition(taskDefinition=migration_family)[
        "taskDefinition"
    ]
    migration_request = _replace_image(migration_current, "migration", images["api"])
    migration_arn = ecs.register_task_definition(**migration_request)["taskDefinition"][
        "taskDefinitionArn"
    ]
    run = ecs.run_task(
        cluster=cluster,
        taskDefinition=migration_arn,
        launchType="FARGATE",
        platformVersion="LATEST",
        networkConfiguration=_network_configuration(),
        count=1,
        startedBy=f"open-civic-ai-{manifest.get('git_sha', 'release')[:24]}",
    )
    if run.get("failures"):
        raise SystemExit("Unable to start migration: " + json.dumps(run["failures"]))
    _wait_task(ecs, cluster, run["tasks"][0]["taskArn"])

    for name, task_definition in registered.items():
        service = _required(f"ECS_{name.upper()}_SERVICE")
        ecs.update_service(
            cluster=cluster,
            service=service,
            taskDefinition=task_definition,
            forceNewDeployment=True,
        )
    ecs.get_waiter("services_stable").wait(
        cluster=cluster,
        services=[_required(f"ECS_{name.upper()}_SERVICE") for name in ("api", "web", "worker")],
    )
    print(json.dumps({"deployed": registered, "migration": migration_arn}, indent=2))


if __name__ == "__main__":
    main()
