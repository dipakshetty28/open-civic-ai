from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database-snapshot", required=True)
    parser.add_argument("--artifact-bucket", required=True)
    parser.add_argument("--index-alias", required=True)
    parser.add_argument("--output", default="reports/recovery-manifest.json")
    args = parser.parse_args()
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "database_snapshot": args.database_snapshot,
        "artifact_bucket": args.artifact_bucket,
        "index_alias": args.index_alias,
    }
    canonical = json.dumps(payload, sort_keys=True).encode()
    payload["sha256"] = hashlib.sha256(canonical).hexdigest()
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
