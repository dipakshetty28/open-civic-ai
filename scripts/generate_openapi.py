from __future__ import annotations

import json
from pathlib import Path

from open_civic_api.main import create_app
from open_civic_domain.config import Settings


def main() -> None:
    app = create_app(Settings(environment="test", database_url="sqlite+aiosqlite:///:memory:"))
    destination = Path("packages/contracts/openapi.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
    destination.write_text(content, encoding="utf-8")
    print(f"Wrote {destination} ({len(content)} bytes)")


if __name__ == "__main__":
    main()
