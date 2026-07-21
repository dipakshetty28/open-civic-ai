"""Initial production domain schema.

Revision ID: 20260720_0001
Revises:
"""

from __future__ import annotations

from alembic import op
from open_civic_domain.models import Base

revision = "20260720_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    # Metadata is the single authoritative schema declaration. This initial bootstrap is
    # deliberately idempotent; all later changes use explicit Alembic operations.
    Base.metadata.create_all(bind=bind, checkfirst=True)
    if bind.dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION open_civic_reject_mutation()
            RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
              RAISE EXCEPTION 'immutable record cannot be changed';
            END;
            $$
            """
        )
        op.execute(
            """
            CREATE OR REPLACE FUNCTION open_civic_protect_published_version()
            RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
              IF OLD.published_at IS NOT NULL THEN
                RAISE EXCEPTION 'published dataset version is immutable';
              END IF;
              RETURN NEW;
            END;
            $$
            """
        )
        op.execute(
            "CREATE TRIGGER audit_events_append_only BEFORE UPDATE OR DELETE ON audit_events "
            "FOR EACH ROW EXECUTE FUNCTION open_civic_reject_mutation()"
        )
        op.execute(
            "CREATE TRIGGER raw_artifacts_immutable BEFORE UPDATE OR DELETE ON raw_artifacts "
            "FOR EACH ROW EXECUTE FUNCTION open_civic_reject_mutation()"
        )
        op.execute(
            "CREATE TRIGGER published_dataset_versions_immutable BEFORE UPDATE OR DELETE ON dataset_versions "
            "FOR EACH ROW EXECUTE FUNCTION open_civic_protect_published_version()"
        )


def downgrade() -> None:
    bind = op.get_bind()
    # Safe only for non-production rollback. Production uses forward-fix migrations.
    if bind.dialect.name == "postgresql":
        op.execute(
            "DROP TRIGGER IF EXISTS published_dataset_versions_immutable ON dataset_versions"
        )
        op.execute("DROP TRIGGER IF EXISTS raw_artifacts_immutable ON raw_artifacts")
        op.execute("DROP TRIGGER IF EXISTS audit_events_append_only ON audit_events")
        op.execute("DROP FUNCTION IF EXISTS open_civic_protect_published_version()")
        op.execute("DROP FUNCTION IF EXISTS open_civic_reject_mutation()")
    Base.metadata.drop_all(bind=bind, checkfirst=True)
