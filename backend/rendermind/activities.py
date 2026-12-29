"""Temporal activities. Each one is safe to retry: finished work is found by its content key."""

import asyncio
import contextlib
import threading
import uuid
from pathlib import Path

from sqlalchemy import select
from temporalio import activity
from temporalio.exceptions import ApplicationError

from . import planner, produce, render, sources, store
from .agents import AgentOutputInvalid, AgentUnavailable, Attempt
from .config import settings
from .db import Export, Project, SceneRender, Session, StoryboardRow
from .schemas import Host, Scene, Storyboard


async def _heartbeat() -> None:
    while True:
        activity.heartbeat()
        await asyncio.sleep(5)


@contextlib.asynccontextmanager
async def _alive():  # type: ignore[no-untyped-def]
    """Heartbeat while a thread works, and tell that thread to stop when the activity is cancelled."""
    stop = threading.Event()
    task = asyncio.create_task(_heartbeat())
    try:
        yield stop
    finally:
        stop.set()
        task.cancel()


async def _source_cards(project_id: uuid.UUID):  # type: ignore[no-untyped-def]
    async with Session() as db:
        source = await store.latest_source(db, project_id)
        project = await db.get(Project, project_id)
    if source is None or project is None:
        raise ApplicationError("project has no source", non_retryable=True)
    digest, cards = sources.parse_cards(Path(source.path))
    if digest != source.sha256:
        raise ApplicationError("the stored source file changed on disk", non_retryable=True)
    return project, digest, cards


@activity.defn
async def list_chapters(project_id: str) -> list[int]:
    pid = uuid.UUID(project_id)
    _, _, cards = await _source_cards(pid)
    await store.set_stage(pid, "planning", "Agents are planning the storyboard")
    return [number for number, _, _ in planner.chapters(cards)]


@activity.defn
async def plan_chapter(project_id: str, chapter: int) -> dict:
    pid = uuid.UUID(project_id)
    _, _, cards = await _source_cards(pid)
    members = [c for c in cards if c.chapter == chapter]
    attempts: list[dict] = []

    def record(role: str, a: Attempt, outcome: str) -> None:
        attempts.append(
            {
                "role": role,
                "provider": a.provider.value,
                "model": a.model,
                "seconds": a.seconds,
                "outcome": outcome,
                "usage": a.usage,
                "output": a.output,
            }
        )

    try:
        async with _alive():
            scenes, findings = await asyncio.to_thread(planner.plan_chapter, members, len(cards), record)
    except AgentUnavailable as exc:
        # Sign-in and quota problems need a person. Retrying would only hide them.
        raise ApplicationError(str(exc), type="AgentUnavailable", non_retryable=True) from exc
    except AgentOutputInvalid as exc:
        raise ApplicationError(str(exc), type="AgentOutputInvalid") from exc
    finally:
        await store.save_attempts(pid, attempts)
    await store.log_event(
        pid, "plan", f"Chapter {chapter}: {len(scenes)} scenes, {len(findings)} open findings"
    )
    return {
        "scenes": [s.model_dump(mode="json") for s in scenes],
        "findings": [f.model_dump(mode="json") for f in findings],
    }


@activity.defn
async def save_storyboard(project_id: str, plans: list[dict]) -> int:
    pid = uuid.UUID(project_id)
    project, digest, cards = await _source_cards(pid)
    scenes = {s["id"]: Scene.model_validate(s) for p in plans for s in p["scenes"]}
    visuals = {c.number: scenes[f"card-{c.number:03}"].visual for c in cards}
    explanations = {c.number: scenes[f"card-{c.number:03}"].explanation for c in cards}
    host = Host(name=settings.host_name, role=settings.host_role) if settings.host_name else None
    board = planner.build_storyboard(
        project.title, digest, cards, visuals, explanations, host, settings.host_spoken
    )
    findings = [f for p in plans for f in p["findings"]]
    findings += [f.model_dump(mode="json") for f in planner.check_storyboard(board, cards)]
    return await store.add_storyboard(pid, board.model_dump(mode="json"), board.digest(), findings)


async def _board(pid: uuid.UUID, revision: int) -> Storyboard:
    async with Session() as db:
        row = await db.scalar(
            select(StoryboardRow).where(StoryboardRow.project_id == pid, StoryboardRow.revision == revision)
        )
    if row is None:
        raise ApplicationError(f"storyboard revision {revision} not found", non_retryable=True)
    return Storyboard.model_validate(row.content)


def still_path(scene: Scene) -> Path:
    return settings.data_dir / "stills" / f"{produce.scene_key(scene, (960, 540))}.jpg"


def _make_still(scene: Scene, stop: threading.Event) -> None:
    target = still_path(scene)
    if target.exists() or stop.is_set():
        return
    job = settings.data_dir / "work" / f"still-{uuid.uuid4().hex}"
    try:
        render.render(scene, 300, (960, 540), job, stills=[285], stop=stop)
        target.parent.mkdir(parents=True, exist_ok=True)
        next(job.glob("still_*.jpg")).replace(target)
    finally:
        produce.shutil.rmtree(job, ignore_errors=True)


@activity.defn
async def render_stills(project_id: str) -> None:
    """Draw every missing picture of the newest storyboard."""
    pid = uuid.UUID(project_id)
    async with Session() as db:
        row = await store.latest_storyboard(db, pid)
    if row is None:
        raise ApplicationError("no storyboard to draw", non_retryable=True)
    board = Storyboard.model_validate(row.content)
    slots = asyncio.Semaphore(3)

    async def one(scene: Scene, stop: threading.Event) -> None:
        async with slots:
            await asyncio.to_thread(_make_still, scene, stop)

    async with _alive() as stop:
        await asyncio.gather(*(one(s, stop) for s in board.scenes))
    await store.log_event(pid, "stills", f"Storyboard pictures for version {row.revision} are ready")


@activity.defn
async def approved_revision(project_id: str) -> int | None:
    return await store.production_allowed(uuid.UUID(project_id))


@activity.defn
async def scene_ids(project_id: str, revision: int) -> list[str]:
    return [s.id for s in (await _board(uuid.UUID(project_id), revision)).scenes]


@activity.defn
async def produce_scene(project_id: str, revision: int, scene_id: str) -> float:
    pid = uuid.UUID(project_id)
    # Checked again here, so no path into production can skip the human gate.
    if await store.production_allowed(pid) != revision:
        raise ApplicationError(
            "this storyboard revision is not approved", type="NotApproved", non_retryable=True
        )
    scene = next(s for s in (await _board(pid, revision)).scenes if s.id == scene_id)
    await store.scene_progress(pid, revision, scene_id, "rendering")
    loop = asyncio.get_running_loop()

    def on_frame(done: int, total: int) -> None:
        asyncio.run_coroutine_threadsafe(
            store.scene_progress(pid, revision, scene_id, "rendering", done, total), loop
        ).result(10)

    try:
        async with _alive() as stop:
            result = await asyncio.to_thread(produce.produce_scene, scene, render.MASTER, on_frame, stop)
    except Exception as exc:
        await store.scene_progress(pid, revision, scene_id, "failed")
        await store.log_event(pid, "failure", f"{scene_id}: {exc}")
        raise
    await store.scene_progress(
        pid, revision, scene_id, "done", result.frames, result.frames, result.model_dump(mode="json")
    )
    return result.seconds


@activity.defn
async def assemble(project_id: str, revision: int) -> str:
    pid = uuid.UUID(project_id)
    board = await _board(pid, revision)
    async with Session() as db:
        rows = await db.scalars(
            select(SceneRender).where(
                SceneRender.project_id == pid,
                SceneRender.storyboard_revision == revision,
                SceneRender.status == "done",
            )
        )
        done = {r.scene_id: produce.SceneResult.model_validate(r.result) for r in rows}
    out = settings.data_dir / "exports" / project_id / f"r{revision}"
    async with _alive():
        report = await asyncio.to_thread(
            produce.assemble, board, [done[s.id] for s in board.scenes], render.MASTER, out
        )
        await asyncio.to_thread(produce.media.proxy, out / "video.mp4", out / "preview-1080p.mp4")
    async with Session.begin() as db:
        db.add(
            Export(
                project_id=pid,
                storyboard_revision=revision,
                digest=report["video_sha256"],
                directory=str(out),
                report=report,
            )
        )
    return report["video_sha256"]


@activity.defn
async def final_approved(project_id: str, digest: str) -> bool:
    return await store.final_allowed(uuid.UUID(project_id), digest)


@activity.defn
async def set_stage(project_id: str, stage: str, message: str, error: str | None = None) -> None:
    await store.set_stage(uuid.UUID(project_id), stage, message, error)


ALL = [
    list_chapters,
    plan_chapter,
    save_storyboard,
    render_stills,
    approved_revision,
    scene_ids,
    produce_scene,
    assemble,
    final_approved,
    set_stage,
]
