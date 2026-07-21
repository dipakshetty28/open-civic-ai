from __future__ import annotations

import asyncio

from sqlalchemy import select

from .config import get_settings
from .database import Database
from .enums import Role
from .models import Base, Membership, User, Workspace


async def _seed() -> None:
    settings = get_settings()
    db = Database(settings)
    if settings.environment not in {"local", "test", "dev"}:
        raise RuntimeError("Seed command is disabled outside local/test/dev")
    async with db.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with db.session() as session:
        user = await session.scalar(select(User).where(User.subject == settings.dev_subject))
        if user is None:
            user = User(
                subject=settings.dev_subject, email=settings.dev_email, display_name="Local Admin"
            )
            session.add(user)
            await session.flush()
        workspace = await session.scalar(select(Workspace).where(Workspace.slug == "local"))
        if workspace is None:
            workspace = Workspace(name="Local OpenCivic Workspace", slug="local")
            session.add(workspace)
            await session.flush()
        membership = await session.scalar(
            select(Membership).where(
                Membership.user_id == user.id,
                Membership.workspace_id == workspace.id,
            )
        )
        if membership is None:
            session.add(
                Membership(user_id=user.id, workspace_id=workspace.id, role=Role.OWNER.value)
            )
    await db.close()
    print("Local development identity and workspace are ready.")


def seed() -> None:
    asyncio.run(_seed())
