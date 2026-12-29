"""Database operations shared by the API and the workers."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from .db import AgentAttempt, Approval, Event, Export, Project, SceneRender, Session, Source, StoryboardRow

GATES = ("screenplay", "storyboard", "final")


async def set_stage(project_id: uuid.UUID, stage: str, message: str, error: str | None = None) -> None:
    async with Session.begin() as db:
        await db.execute(update(Project).where(Project.id == project_id).values(stage=stage, error=error))
        db.add(Event(project_id=project_id, kind="stage", message=message))


async def log_event(project_id: uuid.UUID, kind: str, message: str) -> None:
    async with Session.begin() as db:
        db.add(Event(project_id=project_id, kind=kind, message=message[:2000]))


async def save_attempts(project_id: uuid.UUID, attempts: list[dict]) -> None:
    async with Session.begin() as db:
        db.add_all(AgentAttempt(project_id=project_id, **a) for a in attempts)


async def latest_source(db: AsyncSession, project_id: uuid.UUID) -> Source | None:
    return await db.scalar(
        select(Source).where(Source.project_id == project_id).order_by(Source.revision.desc()).limit(1)
    )


async def latest_storyboard(db: AsyncSession, project_id: uuid.UUID) -> StoryboardRow | None:
    return await db.scalar(
        select(StoryboardRow)
        .where(StoryboardRow.project_id == project_id)
        .order_by(StoryboardRow.revision.desc())
        .limit(1)
    )


async def latest_export(db: AsyncSession, project_id: uuid.UUID) -> Export | None:
    return await db.scalar(
        select(Export).where(Export.project_id == project_id).order_by(Export.created_at.desc()).limit(1)
    )


async def add_storyboard(project_id: uuid.UUID, content: dict, digest: str, findings: list[dict]) -> int:
    async with Session.begin() as db:
        # Lock the project row so two writers cannot claim the same revision.
        await db.execute(select(Project.id).where(Project.id == project_id).with_for_update())
        current = await latest_storyboard(db, project_id)
        if current and current.digest == digest:
            return current.revision
        revision = current.revision + 1 if current else 1
        db.add(
            StoryboardRow(
                project_id=project_id,
                revision=revision,
                digest=digest,
                content=content,
                findings={"items": findings},
            )
        )
        return revision


async def approved(db: AsyncSession, project_id: uuid.UUID, kind: str, digest: str) -> bool:
    """The newest decision on this exact hash decides."""
    decision = await db.scalar(
        select(Approval.decision)
        .where(Approval.project_id == project_id, Approval.kind == kind, Approval.digest == digest)
        .order_by(Approval.created_at.desc())
        .limit(1)
    )
    return decision == "approved"


async def production_allowed(project_id: uuid.UUID) -> int | None:
    """Return the storyboard revision that may be produced, or None while a person still has to decide."""
    async with Session() as db:
        board = await latest_storyboard(db, project_id)
        if board is None:
            return None
        gates = [await approved(db, project_id, k, board.digest) for k in ("screenplay", "storyboard")]
        return board.revision if all(gates) else None


async def final_allowed(project_id: uuid.UUID, digest: str) -> bool:
    async with Session() as db:
        return await approved(db, project_id, "final", digest)


async def scene_progress(
    project_id: uuid.UUID,
    revision: int,
    scene_id: str,
    status: str,
    done: int = 0,
    total: int = 0,
    result: dict | None = None,
) -> None:
    values = {"status": status, "frames_done": done, "frames_total": total, "result": result}
    async with Session.begin() as db:
        await db.execute(
            insert(SceneRender)
            .values(
                id=uuid.uuid4(),
                project_id=project_id,
                storyboard_revision=revision,
                scene_id=scene_id,
                **values,
            )
            .on_conflict_do_update(
                index_elements=["project_id", "storyboard_revision", "scene_id"],
                set_={**values, "updated_at": func.now()},
            )
        )
