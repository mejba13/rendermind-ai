"""Temporal activities. Each one is safe to retry: finished work is found by its content key."""

import asyncio
import contextlib
import hashlib
import heapq
import itertools
import json
import threading
import uuid
from datetime import timedelta
from pathlib import Path
from weakref import WeakKeyDictionary

from pydantic import ValidationError
from sqlalchemy import select
from temporalio import activity
from temporalio.client import WorkflowQueryFailedError, WorkflowQueryRejectedError
from temporalio.exceptions import ApplicationError
from temporalio.service import RPCError

from . import agents, learning, planner, produce, render, sources, standard, store
from .agents import AgentBusy, AgentOutputInvalid, AgentUnavailable, Attempt
from .config import settings
from .db import Export, Project, SceneRender, Session, StoryboardRow
from .schemas import Card, Host, Package, Scene, Storyboard

KEPT_RULES = ("fact-check", "edited")

# Shared by every production, so a series of eight videos does not start eight times the work.
PAUSE_CHECK = 5.0  # seconds
LIMITS = {"plan": 3, "still": 3}
_slots: WeakKeyDictionary[asyncio.AbstractEventLoop, dict[str, asyncio.Semaphore]] = WeakKeyDictionary()


def _slot(kind: str) -> asyncio.Semaphore:
    known = _slots.setdefault(asyncio.get_running_loop(), {})
    return known.setdefault(kind, asyncio.Semaphore(LIMITS[kind]))


class RenderQueue:
    """Gives a free render place to the oldest project, so a series finishes video by video."""

    def __init__(self, places: int) -> None:
        self._free = places
        self._order = itertools.count()
        self._waiting: list[tuple[tuple, int, asyncio.Future[None]]] = []

    def _leave(self) -> None:
        while self._waiting:
            future = heapq.heappop(self._waiting)[2]
            if not future.done():
                future.set_result(None)
                return
        self._free += 1

    @contextlib.asynccontextmanager
    async def place(self, rank: tuple):  # type: ignore[no-untyped-def]
        if self._free:
            self._free -= 1
        else:
            future = asyncio.get_running_loop().create_future()
            heapq.heappush(self._waiting, (rank, next(self._order), future))
            try:
                await future
            except asyncio.CancelledError:
                if future.done() and not future.cancelled():
                    self._leave()
                raise
        try:
            yield
        finally:
            self._leave()


_render_queues: WeakKeyDictionary[asyncio.AbstractEventLoop, RenderQueue] = WeakKeyDictionary()


async def _render_place(project_id: uuid.UUID):  # type: ignore[no-untyped-def]
    async with Session() as db:
        project = await db.get(Project, project_id)
    if project is None:
        raise ApplicationError("the project was deleted", non_retryable=True)
    queue = _render_queues.setdefault(asyncio.get_running_loop(), RenderQueue(settings.render_workers))
    return queue.place(store.render_rank(project))


async def _paused() -> bool:
    """No answer counts as paused, so a scene never starts against the owner's wish."""
    run = activity.client().get_workflow_handle(activity.info().workflow_id)
    try:
        return await run.query("paused", result_type=bool, rpc_timeout=timedelta(seconds=5))
    except (RPCError, WorkflowQueryFailedError, WorkflowQueryRejectedError):
        return True


@contextlib.asynccontextmanager
async def _running_place(project_id: uuid.UUID):  # type: ignore[no-untyped-def]
    """The workflow hands out scenes early, so a pause must also hold the ones that wait in line here."""
    while True:
        async with await _render_place(project_id):
            if not await _paused():
                yield
                return
        while await _paused():  # noqa: ASYNC110 - the state lives in the workflow, so it can only be asked for
            await asyncio.sleep(PAUSE_CHECK)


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
    return project, digest, cards, sources.part_of(Path(source.path))


def _members(cards: list[Card]) -> list[list[Card]]:
    return [members for _, _, members in planner.chapters(cards)]


def _answer_file(pid: uuid.UUID, spec: list) -> Path:
    key = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:32]
    return settings.data_dir / "plans" / str(pid) / f"{key}.json"


def _keep(file: Path, answer: dict) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_suffix(f".{uuid.uuid4().hex[:8]}.part")
    part.write_text(json.dumps(answer))
    part.replace(file)


def _plan_file(pid: uuid.UUID, members: list[Card], total: int | None) -> Path:
    """The name covers everything that shapes the answer, so a changed lesson or prompt is planned again.

    Notes from earlier checks are left out on purpose. They change often, and a finished chapter is still good.
    """
    spec = [
        [c.model_dump(mode="json") for c in members],
        total,
        standard.WRITING,
        standard.EXPLANATION,
        planner.PLAN_PROMPT,
        planner.REVIEW_PROMPT,
        planner.VisualPlan.model_json_schema(),
    ]
    return _answer_file(pid, spec)


def _package_file(pid: uuid.UUID, title: str, cards: list[Card]) -> Path:
    spec = [
        title,
        [c.model_dump(mode="json") for c in cards],
        standard.WRITING,
        planner.PACKAGE_PROMPT,
        planner.PACKAGE_REVIEW_PROMPT,
        Package.model_json_schema(),
    ]
    return _answer_file(pid, spec)


async def _package(
    pid: uuid.UUID, title: str, digest: str, cards: list[Card], record: planner.Record, advice: str
) -> Package | None:
    """The opening, the thumbnail words and the listing. Without them the video uses plain fixed sentences."""
    async with Session() as db:
        row = await store.latest_storyboard(db, pid)
    if row and row.content.get("source_sha256") == digest and row.content.get("package"):
        return Package.model_validate(row.content["package"])
    file = _package_file(pid, title, cards)
    with contextlib.suppress(OSError, ValueError):
        return Package.model_validate_json(file.read_text())
    try:
        package = await asyncio.to_thread(planner.plan_package, title, cards, record, advice)
    except AgentOutputInvalid as exc:
        await store.log_event(pid, "plan", f"No opening line this time: {exc}"[:400])
        return None
    if package:
        _keep(file, package.model_dump(mode="json"))
    message = f"Opening line: {package.hook}" if package else "The fact checker refused the opening line"
    await store.log_event(pid, "plan", message)
    return package


async def _saved_plan(pid: uuid.UUID, digest: str, members: list[Card], total: int | None) -> dict | None:
    """Work that already exists for this chapter: first the storyboard a person may have edited, then agent output."""
    async with Session() as db:
        row = await store.latest_storyboard(db, pid)
    wanted = [f"card-{c.number:03}" for c in members]
    if row and row.content.get("source_sha256") == digest:
        with contextlib.suppress(KeyError, ValidationError):
            by_id = {s["id"]: s for s in row.content["scenes"]}
            scenes = [Scene.model_validate(by_id[i]) for i in wanted]
            # A storyboard from before the video standard may be too long. Its words are written again,
            # unless a person has worked on them.
            found = standard.check_board(Storyboard.model_validate(row.content))
            edited = any(f["rule"] == "edited" for f in row.findings["items"])
            fits = edited or not any(f.severity == "blocking" for f in found)
            if fits and all(s.explanation for s in scenes):
                kept = [
                    f for f in row.findings["items"] if f["scene_id"] in wanted and f["rule"] in KEPT_RULES
                ]
                return {"scenes": [s.model_dump(mode="json") for s in scenes], "findings": kept}
    file = _plan_file(pid, members, total)
    with contextlib.suppress(OSError, ValueError, KeyError):
        plan = json.loads(file.read_text())
        if [Scene.model_validate(s).id for s in plan["scenes"]] == wanted:
            return plan
    return None


def _recorder(attempts: list[dict]) -> planner.Record:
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

    return record


async def _check_edits(pid: uuid.UUID, row: StoryboardRow, board: Storyboard) -> None:
    """Send scenes that a person changed back to the fact checker. Until it answers, they stay marked."""
    edited = {f["scene_id"] for f in row.findings["items"] if f["rule"] == "edited"}
    scenes = [s for s in board.scenes if s.id in edited]
    if not scenes:
        return
    attempts: list[dict] = []
    try:
        async with _slot("plan"):
            found = await asyncio.to_thread(
                planner.review_scenes, scenes, list(range(1, len(scenes) + 1)), _recorder(attempts)
            )
    except (AgentBusy, AgentUnavailable, AgentOutputInvalid) as exc:
        await store.log_event(pid, "failure", f"The fact checker could not check your edits: {exc}")
        return
    finally:
        await store.save_attempts(pid, attempts)
    kept = [f for f in row.findings["items"] if f["scene_id"] not in edited or f["rule"] not in KEPT_RULES]
    await store.replace_findings(row.id, [f.model_dump(mode="json") for f in found] + kept)
    await store.log_event(
        pid, "plan", f"The fact checker read {len(scenes)} edited scenes: {len(found)} findings"
    )


@activity.defn
async def list_chapters(project_id: str) -> list[int]:
    pid = uuid.UUID(project_id)
    _, digest, cards, part = await _source_cards(pid)
    total = None if part else len(cards)
    if not all(await asyncio.gather(*(_saved_plan(pid, digest, m, total) for m in _members(cards)))):
        # Ask before any quota is spent, so a signed-out checker cannot waste the planner's work.
        problems = [p for p in (await asyncio.to_thread(agents.readiness)).values() if p]
        if problems:
            raise ApplicationError(" ".join(problems), type="AgentUnavailable", non_retryable=True)
    await store.set_stage(pid, "planning", "Agents are planning the storyboard")
    return [number for number, _, _ in planner.chapters(cards)]


@contextlib.asynccontextmanager
async def _agent_errors():  # type: ignore[no-untyped-def]
    """Say which faults Temporal may try again."""
    try:
        yield
    except AgentUnavailable as exc:
        # Sign-in and quota problems need a person. Retrying would only hide them.
        raise ApplicationError(str(exc), type="AgentUnavailable", non_retryable=True) from exc
    except AgentBusy as exc:
        # The planner already waited and tried again. Finished chapters are kept for the next start.
        message = f"{exc}. Tried {len(planner.WAITS_S) + 1} times. Continue later; finished chapters are kept"
        raise ApplicationError(message, type="AgentBusy", non_retryable=True) from exc
    except AgentOutputInvalid as exc:
        raise ApplicationError(str(exc), type="AgentOutputInvalid") from exc


@activity.defn
async def plan_chapter(project_id: str, chapter: int) -> dict:
    """Write and check one chapter. The first chapter also brings the package for the whole video."""
    pid = uuid.UUID(project_id)
    project, digest, cards, part = await _source_cards(pid)
    total = None if part else len(cards)
    members = [c for c in cards if c.chapter == chapter]
    notes = (await learning.learned()).notes
    advice = learning.as_prompt(notes)
    plan = await _saved_plan(pid, digest, members, total)
    attempts: list[dict] = []
    try:
        async with _agent_errors(), _alive(), _slot("plan"):
            if plan:
                message = f"Chapter {chapter}: kept the {len(members)} scenes already planned"
            else:
                scenes, findings = await asyncio.to_thread(
                    planner.plan_chapter,
                    members,
                    total,
                    _recorder(attempts),
                    advice=advice,
                    terms=len(cards),
                )
                plan = {
                    "scenes": [s.model_dump(mode="json") for s in scenes],
                    "findings": [f.model_dump(mode="json") for f in findings],
                }
                _keep(_plan_file(pid, members, total), plan)
                message = f"Chapter {chapter}: {len(scenes)} scenes, {len(findings)} open findings"
                if notes:
                    message += f". Used {len(notes)} notes from earlier checks"
            await store.log_event(pid, "plan", message)
            if chapter == cards[0].chapter:
                package = await _package(pid, project.title, digest, cards, _recorder(attempts), advice)
                plan = {**plan, "package": package and package.model_dump(mode="json")}
    finally:
        await store.save_attempts(pid, attempts)
    return plan


@activity.defn
async def save_storyboard(project_id: str, plans: list[dict]) -> int:
    pid = uuid.UUID(project_id)
    project, digest, cards, part = await _source_cards(pid)
    scenes = {s["id"]: Scene.model_validate(s) for p in plans for s in p["scenes"]}
    visuals = {c.number: scenes[f"card-{c.number:03}"].visual for c in cards}
    explanations = {c.number: scenes[f"card-{c.number:03}"].explanation for c in cards}
    host = Host(name=settings.host_name, role=settings.host_role) if settings.host_name else None
    packaged = next((p["package"] for p in plans if p.get("package")), None)
    package = Package.model_validate(packaged) if packaged else None
    board = planner.build_storyboard(
        project.title, digest, cards, visuals, explanations, host, settings.host_spoken, part, package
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

    async def one(scene: Scene, stop: threading.Event) -> None:
        async with _slot("still"):
            await asyncio.to_thread(_make_still, scene, stop)

    async with _alive() as stop:
        await asyncio.gather(*(one(s, stop) for s in board.scenes))
        if settings.auto_approve:
            await _check_edits(pid, row, board)
    await store.log_event(pid, "stills", f"Storyboard pictures for version {row.revision} are ready")


@activity.defn
async def approved_revision(project_id: str) -> int | None:
    pid = uuid.UUID(project_id)
    await store.auto_approve_plan(pid)
    return await store.production_allowed(pid)


@activity.defn
async def scene_ids(project_id: str, revision: int) -> list[str]:
    return [s.id for s in (await _board(uuid.UUID(project_id), revision)).scenes]


@activity.defn
async def produce_scene(project_id: str, revision: int, scene_id: str) -> float:
    pid = uuid.UUID(project_id)
    # Checked again here, so no path into production can skip the approval.
    if await store.production_allowed(pid) != revision:
        raise ApplicationError(
            "this storyboard revision is not approved", type="NotApproved", non_retryable=True
        )
    scene = next(s for s in (await _board(pid, revision)).scenes if s.id == scene_id)
    loop = asyncio.get_running_loop()

    def on_frame(done: int, total: int) -> None:
        asyncio.run_coroutine_threadsafe(
            store.scene_progress(pid, revision, scene_id, "rendering", done, total), loop
        ).result(10)

    await store.clear_interrupted(pid, revision, scene_id)
    try:
        async with _alive() as stop, _running_place(pid):
            await store.scene_progress(pid, revision, scene_id, "rendering")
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
    pid = uuid.UUID(project_id)
    await store.auto_approve_final(pid, digest)
    return await store.final_allowed(pid, digest)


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
