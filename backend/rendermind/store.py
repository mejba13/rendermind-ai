"""Database operations shared by the API and the workers."""

import re
import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .db import AgentAttempt, Approval, Event, Export, Project, SceneRender, Session, Source, StoryboardRow

GATES = ("screenplay", "storyboard", "final")
AUTOMATIC = "Automatic approval"  # recorded as the reviewer, so it never looks like a person decided


_IN_SERIES = re.compile(r", part (\d+) of \d+$")


def render_rank(project: Project) -> tuple[datetime, int]:
    """Oldest lesson first, and inside a series part 1 first.

    The parts of one upload are stored one millisecond apart, with part 1 as the newest, so lists read in order.
    """
    found = _IN_SERIES.search(project.title)
    part = int(found[1]) if found else 1
    return project.created_at + timedelta(milliseconds=part - 1), part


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


async def replace_findings(storyboard_id: uuid.UUID, findings: list[dict]) -> None:
    async with Session.begin() as db:
        await db.execute(
            update(StoryboardRow)
            .where(StoryboardRow.id == storyboard_id)
            .values(findings={"items": findings})
        )


async def approved(db: AsyncSession, project_id: uuid.UUID, kind: str, digest: str) -> bool:
    """The newest decision on this exact hash decides."""
    decision = await db.scalar(
        select(Approval.decision)
        .where(Approval.project_id == project_id, Approval.kind == kind, Approval.digest == digest)
        .order_by(Approval.created_at.desc())
        .limit(1)
    )
    return decision == "approved"


async def _auto_approve(
    db: AsyncSession, project_id: uuid.UUID, kind: str, digest: str, findings: list[dict]
) -> None:
    """Approve one exact hash. Blocking problems, edits no agent has checked and any earlier decision always win."""
    unchecked = any(f["severity"] == "blocking" or f["rule"] == "edited" for f in findings)
    if not settings.auto_approve or unchecked:
        return
    decided = select(Approval.id).where(
        Approval.project_id == project_id, Approval.kind == kind, Approval.digest == digest
    )
    if await db.scalar(decided.limit(1)):
        return
    note = f"The checks found no blocking problem. {len(findings)} warnings stay on record."
    db.add(
        Approval(
            project_id=project_id,
            kind=kind,
            digest=digest,
            decision="approved",
            reviewer=AUTOMATIC,
            note=note,
        )
    )
    what = "final video" if kind == "final" else kind
    db.add(Event(project_id=project_id, kind="approval", message=f"{what} approved automatically. {note}"))


async def auto_approve_plan(project_id: uuid.UUID) -> None:
    """Only once the pictures exist, because drawing them is what checks the layout."""
    async with Session.begin() as db:
        project = await db.get(Project, project_id, with_for_update=True)
        board = await latest_storyboard(db, project_id)
        if project and board and project.stage == "awaiting_plan_approval":
            for kind in ("screenplay", "storyboard"):
                await _auto_approve(db, project_id, kind, board.digest, board.findings["items"])


async def auto_approve_final(project_id: uuid.UUID, digest: str) -> None:
    async with Session.begin() as db:
        await db.get(Project, project_id, with_for_update=True)
        export = await latest_export(db, project_id)
        board = await latest_storyboard(db, project_id)
        current = (
            export and board and export.storyboard_revision == board.revision and export.digest == digest
        )
        if export and current and not export.report["blocking"]:
            await _auto_approve(db, project_id, "final", digest, export.report["findings"])


async def approve_samples() -> None:
    """A demo has no workflow that would ask for its approval, so the worker does it when it starts."""
    async with Session() as db:
        waiting = list(
            await db.scalars(
                select(Project.id).where(Project.demo, Project.stage == "awaiting_final_approval")
            )
        )
        exports = {pid: await latest_export(db, pid) for pid in waiting}
    for pid, export in exports.items():
        if export is None:
            continue
        await auto_approve_final(pid, export.digest)
        if await final_allowed(pid, export.digest):
            await set_stage(pid, "approved", "Approved and ready to export")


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


async def clear_interrupted(project_id: uuid.UUID, revision: int, scene_id: str) -> None:
    """A render that a restart cut off is waiting again, so it must not look like running work."""
    async with Session.begin() as db:
        await db.execute(
            delete(SceneRender).where(
                SceneRender.project_id == project_id,
                SceneRender.storyboard_revision == revision,
                SceneRender.scene_id == scene_id,
                SceneRender.status == "rendering",
            )
        )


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
