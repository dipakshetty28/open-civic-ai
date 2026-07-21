from __future__ import annotations

import argparse
import os

import boto3


def required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Missing required environment variable: {name}")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Roll an ECS service back to an explicitly approved task revision"
    )
    parser.add_argument("--service", choices=["api", "web", "worker"], required=True)
    parser.add_argument("--task-definition", required=True)
    args = parser.parse_args()
    cluster = required("ECS_CLUSTER")
    service = required(f"ECS_{args.service.upper()}_SERVICE")
    ecs = boto3.client("ecs")
    ecs.update_service(
        cluster=cluster,
        service=service,
        taskDefinition=args.task_definition,
        forceNewDeployment=True,
    )
    ecs.get_waiter("services_stable").wait(cluster=cluster, services=[service])
    print(f"{service} is stable on {args.task_definition}")


if __name__ == "__main__":
    main()
