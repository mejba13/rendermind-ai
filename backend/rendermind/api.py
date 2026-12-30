"""Local control plane. Every route needs the token from .env, and the server binds to 127.0.0.1."""

import asyncio
import contextlib
import hashlib
import json
import shutil
import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Cookie, FastAPI, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, StringConstraints, ValidationError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.trustedhost import TrustedHostMiddleware
from temporalio.api.enums.v1 import TaskQueueType
from temporalio.api.taskqueue.v1 import TaskQueue
from temporalio.api.workflowservice.v1 import DescribeTaskQueueRequest
from temporalio.client import Client, WorkflowExecutionStatus
from temporalio.common import WorkflowIDConflictPolicy
from temporalio.service import RPCError, RPCStatusCode

from . import agents, auth, cleanup, lesson, planner, sources, standard, store, studio
from .activities import KEPT_RULES, still_path
from .auth import Guard
from .config import settings
from .db import AgentAttempt, Approval, Claim, Event, Project, SceneRender, Session, Source
from .schemas import EXPLANATION_MAX, Finding, Scene, Storyboard, Visual
from .workflow import ProductionWorkflow

BUNDLE = {
    "video.mp4",
    "preview-1080p.mp4",
    "captions.srt",
    "captions.vtt",
    "chapters.txt",
    "youtube.txt",
    "storyboard.json",
    "evidence.json",
    "qa-report.json",
}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    if len(settings.api_token.get_secret_value()) < 32:
        raise RuntimeError("RENDERMIND_API_TOKEN is missing. Run scripts/setup.sh")
    app.state.temporal = await Client.connect(settings.temporal_address, lazy=True)
    yield


app = FastAPI(title="RenderMind AI", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "test"])
app.include_router(studio.router)


@app.get("/api/session")
def session(authorization: Annotated[str, Header()] = "", rm_session: Annotated[str, Cookie()] = "") -> dict:
    """Open to everyone, so the page can choose between the studio and the sign-in screen before it draws."""
    try:
        user = auth.signed_in(authorization, rm_session)
    except HTTPException:
        user = None
    return {"user": user, "admin_ready": auth.admin_ready()}


@app.post("/api/session")
def sign_in(body: auth.SignIn, response: Response) -> dict[str, str]:
    return {"user": auth.sign_in(body, response)}


@app.delete("/api/session", status_code=204)
def sign_out(response: Response) -> None:
    response.delete_cookie(auth.COOKIE, httponly=True, samesite="strict")


@app.get("/api/health")
async def health(request: Request) -> dict[str, Any]:
    checks: dict[str, Any] = {
        "blender": settings.blender_path.exists(),
        "voice_model": settings.model_dir.exists(),
        "ffmpeg": shutil.which("ffmpeg") is not None,
        "free_gb": round(shutil.disk_usage(settings.data_dir).free / 1e9, 1),
    }
    try:
        async with Session() as db:
            await db.execute(select(1))
        checks["database"] = True
    except Exception:
        checks["database"] = False
    try:
        checks["temporal"] = await request.app.state.temporal.service_client.check_health()
    except RPCError:
        checks["temporal"] = False
    checks["worker"] = checks["temporal"] and await _worker_online(request)
    return checks


async def _worker_online(request: Request) -> bool:
    """Temporal remembers a poller for five minutes, so only a recent poll counts as online."""
    client = request.app.state.temporal
    try:
        answer = await client.workflow_service.describe_task_queue(
            DescribeTaskQueueRequest(
                namespace=client.namespace,
                task_queue=TaskQueue(name=settings.task_queue),
                task_queue_type=TaskQueueType.TASK_QUEUE_TYPE_WORKFLOW,
            ),
            timeout=timedelta(seconds=2),
        )
    except RPCError:
        return False
    # A poll waits up to a minute before it is renewed.
    return any(
        time.time() - p.last_access_time.ToDatetime(tzinfo=UTC).timestamp() < 90 for p in answer.pollers
    )


_readiness: tuple[float, dict[str, str | None]] = (0.0, {})
_readiness_lock = asyncio.Lock()


@app.get("/api/agents", dependencies=Guard)
async def agent_readiness() -> dict[str, str | None]:
    """The sign-in problem of each CLI, or null. Kept for a minute because each check starts a process."""
    global _readiness
    async with _readiness_lock:
        checked, state = _readiness
        if not state or time.monotonic() - checked > 60:
            state = {str(k): v for k, v in (await asyncio.to_thread(agents.readiness)).items()}
            _readiness = (time.monotonic(), state)
    return state


def _not_demo(project: Project) -> None:
    if project.demo:
        raise HTTPException(409, "This is a demo project. Add your own lesson to run a production")


async def _project(project_id: uuid.UUID) -> Project:
    async with Session() as db:
        project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    return project


def _bundle_files(directory: str) -> list[str]:
    return sorted(name for name in BUNDLE if (Path(directory) / name).exists())


def _summary(p: Project) -> dict[str, Any]:
    return {
        "id": p.id,
        "title": p.title,
        "audience": p.audience,
        "stage": p.stage,
        "error": p.error,
        "created_at": p.created_at,
        "demo": p.demo,
        "cover": p.cover_scene,
    }


class Pasted(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=80, max_length=lesson.MAX_CHARS)]


_drafts: dict[
    uuid.UUID, dict[str, Any]
] = {}  # not saved: a draft becomes real when a project is made from it
_draft_tasks: set[asyncio.Task[None]] = set()


async def _organise(draft: dict[str, Any], text: str) -> None:
    try:
        result = await asyncio.to_thread(
            lesson.organise,
            text,
            lambda role, attempt, outcome: None,
            lambda message: draft.update(step=message),
        )
        draft.update(state="ready", result=result)
    except (lesson.LessonError, agents.AgentUnavailable, agents.AgentBusy, agents.AgentOutputInvalid) as exc:
        draft.update(state="failed", error=str(exc))
    except Exception:
        draft.update(state="failed", error="The agents stopped by an unexpected problem. Try again")
        raise


@app.post("/api/lessons", status_code=202, dependencies=Guard)
async def sort_pasted_text(body: Pasted) -> dict[str, Any]:
    """Agents need a minute or more, so the studio asks for the result with the returned id."""
    if sum(d["state"] == "working" for d in _drafts.values()) >= 2:
        raise HTTPException(429, "Two texts are being sorted now. Wait for one to finish")
    while len(_drafts) >= 20:
        _drafts.pop(next(i for i, d in _drafts.items() if d["state"] != "working"))
    draft_id = uuid.uuid4()
    _drafts[draft_id] = {"state": "working", "step": "Starting", "result": None, "error": None}
    task = asyncio.create_task(_organise(_drafts[draft_id], body.text))
    _draft_tasks.add(task)
    task.add_done_callback(_draft_tasks.discard)
    return {"id": draft_id}


@app.get("/api/lessons/{draft_id}", dependencies=Guard)
async def read_draft(draft_id: uuid.UUID) -> dict[str, Any]:
    if draft_id not in _drafts:
        raise HTTPException(404, "The studio restarted while it sorted your text. Send it again")
    return _drafts[draft_id]


class LessonText(BaseModel):
    text: str = Field(min_length=1, max_length=sources.MAX_BYTES)


@app.post("/api/lessons/parts", dependencies=Guard)
async def lesson_parts(body: LessonText) -> dict[str, list[int]]:
    """How the studio would cut this lesson, so a person sees it before anything is created."""
    try:
        cards = await asyncio.to_thread(sources.parse_text, body.text)
    except sources.SourceError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"parts": standard.plan_parts(cards)}


@app.post("/api/projects", status_code=201, dependencies=Guard)
async def create_project(
    title: Annotated[str, Form(min_length=1, max_length=80)],
    audience: Annotated[str, Form(min_length=1, max_length=80)],
    rights: Annotated[Literal["owned", "licensed", "public-domain"], Form()],
    file: UploadFile,
) -> dict[str, Any]:
    """One project for each video. A lesson that needs more than five minutes becomes a series."""
    data = await file.read(sources.MAX_BYTES + 1)
    name = Path(file.filename or "").name
    if Path(name).suffix.lower() not in {".md", ".txt"}:
        raise HTTPException(415, "Only .md and .txt sources are supported right now")
    if len(data) > sources.MAX_BYTES:
        raise HTTPException(413, "The source is larger than 5 MB")
    path = _store(data)
    try:
        _, cards = await asyncio.to_thread(sources.parse_cards, path)
    except sources.SourceError as exc:
        raise HTTPException(422, str(exc)) from exc
    files, titles, names = [path], [title], [name]
    sizes = standard.plan_parts(cards)
    if len(sizes) > 1:
        try:
            texts = await asyncio.to_thread(sources.split, data.decode("utf-8"), sizes)
        except sources.SourceError as exc:
            raise HTTPException(422, str(exc)) from exc
        files = await asyncio.to_thread(lambda: [_store(text.encode()) for text in texts])
        titles = [f"{title}, part {n} of {len(texts)}" for n in range(1, len(texts) + 1)]
        names = [f"{Path(name).stem} (part {n}){Path(name).suffix}" for n in range(1, len(texts) + 1)]
    ids = [uuid.uuid4() for _ in files]
    now = datetime.now(UTC)
    async with Session.begin() as db:
        for i, (project_id, part, heading, filename) in enumerate(
            zip(ids, files, titles, names, strict=True)
        ):
            # Part 1 counts as the newest, so a list that shows the newest first reads in order.
            await _add_project(
                db, project_id, heading, audience, rights, part, filename, now - timedelta(milliseconds=i)
            )
    return {"id": ids[0], "ids": ids}


def _store(data: bytes) -> Path:
    """The server picks the stored name, so an uploaded name can never choose a path."""
    path = settings.data_dir / "sources" / f"{hashlib.sha256(data).hexdigest()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


async def _add_project(
    db: AsyncSession,
    project_id: uuid.UUID,
    title: str,
    audience: str,
    rights: str,
    path: Path,
    filename: str,
    at: datetime,
) -> None:
    digest, cards = sources.parse_cards(path)
    db.add(Project(id=project_id, title=title, audience=audience, created_at=at))
    await db.flush()
    source = Source(
        project_id=project_id, revision=1, filename=filename, sha256=digest, path=str(path), rights=rights
    )
    db.add(source)
    await db.flush()
    db.add_all(
        Claim(
            source_id=source.id,
            number=c.number,
            term=c.term,
            text=c.definition,
            line=c.evidence.line,
            origin=c.evidence.origin,
        )
        for c in cards
    )
    message = f"Read {len(cards)} terms from {filename}"
    db.add(Event(project_id=project_id, kind="ingest", message=message, created_at=at))


@app.delete("/api/projects/{project_id}", status_code=204, dependencies=Guard)
async def delete_project(project_id: uuid.UUID, request: Request) -> None:
    """Remove a video with its plan, approvals and history. Files that another project uses stay."""
    project = await _project(project_id)
    if not project.demo:
        try:
            # Terminate, because a cancelled workflow would still write a stage for a project that is gone.
            await _handle(request, project_id).terminate(reason="project deleted")
        except RPCError as exc:
            if exc.status != RPCStatusCode.NOT_FOUND:
                raise HTTPException(
                    503, "The workflow engine did not answer, so nothing was deleted"
                ) from exc
    async with Session.begin() as db:
        files = [] if project.demo else await cleanup.own_files(db, project_id)
        await db.execute(delete(Project).where(Project.id == project_id))
    await asyncio.to_thread(cleanup.remove, files)


@app.get("/api/projects/{project_id}", dependencies=Guard)
async def get_project(project_id: uuid.UUID, request: Request) -> dict[str, Any]:
    project = await _project(project_id)
    async with Session() as db:
        source = await store.latest_source(db, project_id)
        board = await store.latest_storyboard(db, project_id)
        export = await store.latest_export(db, project_id)
        renders = list(
            await db.scalars(
                select(SceneRender).where(
                    SceneRender.project_id == project_id,
                    SceneRender.storyboard_revision == (board.revision if board else 0),
                )
            )
        )
        approvals = list(
            await db.scalars(
                select(Approval).where(Approval.project_id == project_id).order_by(Approval.created_at.desc())
            )
        )
        attempts = list(
            await db.scalars(
                select(AgentAttempt)
                .where(AgentAttempt.project_id == project_id)
                .order_by(AgentAttempt.created_at)
            )
        )
        events = list(
            await db.scalars(
                select(Event).where(Event.project_id == project_id).order_by(Event.id.desc()).limit(60)
            )
        )
        digests = {
            "screenplay": board.digest if board else None,
            "storyboard": board.digest if board else None,
            "final": export.digest
            if export and board and export.storyboard_revision == board.revision
            else None,
        }
        gates = {k: bool(d) and await store.approved(db, project_id, k, d) for k, d in digests.items()}
    return {
        **_summary(project),
        "paused": await studio.is_paused(request, project_id) if project.stage == "rendering" else False,
        "youtube": studio.youtube_state(project, export),
        "source": source and {"filename": source.filename, "sha256": source.sha256, "rights": source.rights},
        "storyboard": board
        and {
            "revision": board.revision,
            "digest": board.digest,
            "content": board.content,
            "findings": board.findings["items"],
        },
        "renders": [
            {
                "scene_id": r.scene_id,
                "status": r.status,
                "done": r.frames_done,
                "total": r.frames_total,
                "at": r.updated_at,
            }
            for r in renders
        ],
        "export": export
        and {
            "digest": export.digest,
            "report": export.report,
            "revision": export.storyboard_revision,
            "files": await asyncio.to_thread(_bundle_files, export.directory),
        },
        "gates": {k: {"digest": digests[k], "approved": gates[k]} for k in store.GATES},
        "approvals": [
            {
                "kind": a.kind,
                "decision": a.decision,
                "digest": a.digest,
                "reviewer": a.reviewer,
                "note": a.note,
                "at": a.created_at,
            }
            for a in approvals
        ],
        "attempts": [
            {
                "role": a.role,
                "provider": a.provider,
                "model": a.model,
                "seconds": a.seconds,
                "outcome": a.outcome,
                "usage": a.usage,
                "at": a.created_at,
            }
            for a in attempts
        ],
        "events": [{"id": e.id, "kind": e.kind, "message": e.message, "at": e.created_at} for e in events],
    }


@app.get("/api/projects/{project_id}/events", dependencies=Guard)
async def stream(project_id: uuid.UUID, request: Request) -> StreamingResponse:
    """Server-sent events. Each message says that state changed; the page then reads the project again."""
    await _project(project_id)

    async def feed() -> AsyncIterator[str]:
        last = None
        while not await request.is_disconnected():
            async with Session() as db:
                stage = await db.scalar(select(Project.stage).where(Project.id == project_id))
                event = await db.scalar(
                    select(Event.id).where(Event.project_id == project_id).order_by(Event.id.desc()).limit(1)
                )
                moved = await db.scalar(
                    select(SceneRender.updated_at)
                    .where(SceneRender.project_id == project_id)
                    .order_by(SceneRender.updated_at.desc())
                    .limit(1)
                )
            state = json.dumps([stage, event, str(moved)])
            yield f"data: {state}\n\n" if state != last else ": alive\n\n"
            last = state
            await asyncio.sleep(2)

    return StreamingResponse(feed(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


def _handle(request: Request, project_id: uuid.UUID):  # type: ignore[no-untyped-def]
    return request.app.state.temporal.get_workflow_handle(f"production-{project_id}")


@app.post("/api/projects/{project_id}/start", status_code=202, dependencies=Guard)
async def start(project_id: uuid.UUID, request: Request) -> None:
    """Start or continue. Finished scenes are reused, so this is also the retry button."""
    _not_demo(await _project(project_id))
    await request.app.state.temporal.start_workflow(
        ProductionWorkflow.run,
        str(project_id),
        id=f"production-{project_id}",
        task_queue=settings.task_queue,
        id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
    )


@app.post("/api/projects/{project_id}/{action}", status_code=202, dependencies=Guard)
async def control(
    project_id: uuid.UUID, action: Literal["pause", "resume", "cancel"], request: Request
) -> None:
    await _project(project_id)
    handle = _handle(request, project_id)
    try:
        if (await handle.describe()).status != WorkflowExecutionStatus.RUNNING:
            raise HTTPException(409, "Nothing is running for this project")
        if action == "cancel":
            await handle.cancel()
        else:
            await handle.signal(ProductionWorkflow.pause if action == "pause" else ProductionWorkflow.resume)
    except RPCError as exc:
        raise HTTPException(409, "Nothing is running for this project") from exc
    await store.log_event(project_id, "control", f"{action} requested")


class Decision(BaseModel):
    kind: Literal["screenplay", "storyboard", "final"]
    decision: Literal["approved", "rejected"]
    digest: str
    reviewer: str = Field(min_length=2, max_length=80)
    note: str = Field(default="", max_length=2000)


@app.post("/api/projects/{project_id}/decisions/new", status_code=201, dependencies=Guard)
async def decide(project_id: uuid.UUID, body: Decision, request: Request) -> None:
    project = await _project(project_id)
    if body.kind != "final":
        _not_demo(project)
    if body.kind != "final" and project.stage in {"planning", "storyboarding"}:
        raise HTTPException(409, "The storyboard pictures are not ready yet")
    if body.reviewer.strip().lower() == store.AUTOMATIC.lower():
        raise HTTPException(422, "This name is kept for automatic approvals")
    async with Session.begin() as db:
        board = await store.latest_storyboard(db, project_id)
        if body.kind == "final":
            export = await store.latest_export(db, project_id)
            current = export and export.digest
            blocking = export.report["blocking"] if export else 0
            if export and board and export.storyboard_revision != board.revision:
                raise HTTPException(409, "The storyboard changed after this video was made")
        else:
            current = board and board.digest
            blocking = sum(f["severity"] == "blocking" for f in board.findings["items"]) if board else 0
        if current is None or current != body.digest:
            raise HTTPException(409, "This is not the current version. Reload and review it again")
        if body.decision == "approved" and blocking:
            raise HTTPException(409, f"{blocking} blocking problems must be fixed first")
        db.add(Approval(project_id=project_id, **body.model_dump()))
        db.add(
            Event(
                project_id=project_id,
                kind="approval",
                message=f"{body.kind} {body.decision} by {body.reviewer}",
            )
        )
    if project.demo:
        # A demo has no workflow that could move it on.
        if body.decision == "approved":
            await store.set_stage(project_id, "approved", "Approved and ready to export")
        return
    try:
        await _handle(request, project_id).signal(ProductionWorkflow.changed)
    except RPCError:
        await store.log_event(project_id, "control", "Decision saved. Press Continue to resume production")


class VisualEdit(BaseModel):
    visual: Visual
    base_digest: str


class ExplanationEdit(BaseModel):
    # A person may write less than the agent, but not more.
    explanation: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=40, max_length=EXPLANATION_MAX)
    ]
    base_digest: str


async def _edit_scene(
    request: Request, project_id: uuid.UUID, scene_id: str, base_digest: str, change: Callable[[Scene], Scene]
) -> dict[str, Any]:
    """Save a new storyboard revision. The new hash has no approvals, so old ones stop counting."""
    project = await _project(project_id)
    _not_demo(project)
    if project.stage in {"planning", "storyboarding", "rendering", "assembling"}:
        raise HTTPException(409, "Work is running on this version. Wait for it or cancel production first")
    async with Session() as db:
        row = await store.latest_storyboard(db, project_id)
        source = await store.latest_source(db, project_id)
    if row is None or source is None:
        raise HTTPException(404, "No storyboard yet")
    if row.digest != base_digest:
        raise HTTPException(409, "The storyboard changed. Reload first")
    board = Storyboard.model_validate(row.content)
    if scene_id not in {s.id for s in board.scenes}:
        raise HTTPException(404, "Scene not found")
    scenes = [change(s) if s.id == scene_id else s for s in board.scenes]
    new = board.model_copy(update={"scenes": scenes})
    if new.digest() == row.digest:
        return {"revision": row.revision, "digest": row.digest}
    _, cards = sources.parse_cards(Path(source.path))
    kept = [f for f in row.findings["items"] if f["rule"] in KEPT_RULES and f["scene_id"] != scene_id]
    mine = [f for f in row.findings["items"] if f["scene_id"] == scene_id]
    edited = next((Finding.model_validate(f) for f in mine if f["rule"] == "edited"), None)
    if edited is None:
        # The checker has not seen this change, so say so instead of clearing its findings.
        message = "A person changed this scene after the fact check. Read it again before you approve."
        if old := [f["message"] for f in mine if f["rule"] == "fact-check"]:
            message += f" The checker had said: {' '.join(old)}"
        edited = Finding(rule="edited", severity="warning", message=message, scene_id=scene_id)
    checks = [f.model_dump(mode="json") for f in (edited, *planner.check_storyboard(new, cards))]
    revision = await store.add_storyboard(
        project_id, new.model_dump(mode="json"), new.digest(), kept + checks
    )
    await store.log_event(project_id, "edit", f"{scene_id} changed. Version {revision} needs approval")
    with contextlib.suppress(RPCError):
        await _handle(request, project_id).signal(ProductionWorkflow.changed)
    return {"revision": revision, "digest": new.digest()}


@app.put("/api/projects/{project_id}/scenes/{scene_id}/visual", dependencies=Guard)
async def edit_visual(
    project_id: uuid.UUID, scene_id: str, body: VisualEdit, request: Request
) -> dict[str, Any]:
    def change(scene: Scene) -> Scene:
        return scene.model_copy(update={"visual": body.visual})

    return await _edit_scene(request, project_id, scene_id, body.base_digest, change)


@app.put("/api/projects/{project_id}/scenes/{scene_id}/explanation", dependencies=Guard)
async def edit_explanation(
    project_id: uuid.UUID, scene_id: str, body: ExplanationEdit, request: Request
) -> dict[str, Any]:
    """Only the teacher's own words change here. The definition stays tied to the source line."""

    def change(scene: Scene) -> Scene:
        if scene.kind != "card":
            raise HTTPException(409, "Only a term has an explanation")
        narration = planner.card_words(scene.title, scene.body, body.explanation)
        return scene.model_copy(update={"explanation": body.explanation, "narration": narration})

    return await _edit_scene(request, project_id, scene_id, body.base_digest, change)


@app.get("/api/projects/{project_id}/scenes/{scene_id}/still", dependencies=Guard)
async def still(project_id: uuid.UUID, scene_id: str) -> FileResponse:
    async with Session() as db:
        row = await store.latest_storyboard(db, project_id)
    found = next((s for s in (row.content["scenes"] if row else []) if s["id"] == scene_id), None)
    if found is None:
        raise HTTPException(404, "Scene not found")
    # A finished scene shows its own frame, because the template may have changed since it was rendered.
    if finished := await studio.scene_file(project_id, scene_id, "poster.jpg"):
        return FileResponse(finished)
    try:
        path = still_path(Scene.model_validate(found))
    except ValidationError as exc:
        raise HTTPException(409, "This scene uses an older format") from exc
    if not path.exists():
        raise HTTPException(404, "No picture has been rendered for this scene yet")
    return FileResponse(path)


@app.get("/api/projects/{project_id}/files/{name}", dependencies=Guard)
async def bundle_file(project_id: uuid.UUID, name: str) -> FileResponse:
    if name not in BUNDLE:
        raise HTTPException(404, "File not found")
    async with Session() as db:
        export = await store.latest_export(db, project_id)
    path = Path(export.directory) / name if export else None
    if path is None or not path.exists():
        raise HTTPException(404, "File not found")
    return FileResponse(path, filename=None if name == "preview-1080p.mp4" else name)
