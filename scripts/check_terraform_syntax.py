from __future__ import annotations

from pathlib import Path

import hcl2


def main() -> None:
    failures: list[str] = []
    files = sorted(Path("infra/terraform").rglob("*.tf"))
    if not files:
        raise SystemExit("No Terraform files found")
    for path in files:
        try:
            with path.open(encoding="utf-8") as handle:
                hcl2.load(handle)  # type: ignore[attr-defined]
        except Exception as exc:  # parser exception types are not stable
            failures.append(f"{path}: {type(exc).__name__}: {exc}")
    if failures:
        raise SystemExit("Terraform HCL parsing failed:\n" + "\n".join(failures))
    print(f"Parsed {len(files)} Terraform files successfully.")


if __name__ == "__main__":
    main()
