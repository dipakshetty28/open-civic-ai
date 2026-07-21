from pathlib import Path


def test_initial_migration_exists() -> None:
    migration = Path("migrations/versions/20260720_0001_initial.py")
    assert migration.exists()
    assert "CREATE EXTENSION IF NOT EXISTS vector" in migration.read_text()
