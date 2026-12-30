"""Local control plane. Every route needs the token from .env, and the server binds to 127.0.0.1."""

import asyncio
import contextlib
import hashlib
import hmac
import json
import shutil
import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Cookie, Depends, FastAPI, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, StringConstraints, ValidationError
from sqlalchemy import select
from starlette.middleware.trustedhost import TrustedHostMiddleware
from temporalio.client import Client, WorkflowExecutionStatus
from temporalio.common import WorkflowIDConflictPolicy
from temporalio.service import RPCError

from . import agents, planner, sources, store
from .activities import KEPT_RULES, still_path
from .config import settings
from .db import AgentAttempt, Approval, Claim, Event, Project, SceneRender, Session, Source
from .schemas import Finding, Scene, Storyboard, Visual
from .workflow import ProductionWorkflow

BUNDLE = {
    "video.mp4",
    "preview-1080p.mp4",
    "captions.srt",
    "captions.vtt",
    "chapters.txt",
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


def signed_in(authorization: Annotated[str, Header()] = "", rm_token: Annotated[str, Cookie()] = "") -> None:
    given = authorization.removeprefix("Bearer ") or rm_token
    if not hmac.compare_digest(given.encode(), settings.api_token.get_secret_value().encode()):
        raise HTTPException(401, "Sign in with the token from .env")


app = FastAPI(title="RenderMind AI", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "test"])
Guard = [Depends(signed_in)]


class Token(BaseModel):
    token: str


@app.post("/api/session", status_code=204)
def sign_in(body: Token, response: Response) -> None:
    signed_in(authorization=f"Bearer {body.token}")
    response.set_cookie("rm_token", body.token, httponly=True, samesite="strict", max_age=30 * 86400)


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
    return checks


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


async def _paused(request: Request, project_id: uuid.UUID) -> bool | None:
    """None means the workflow did not answer, which the studio shows as unknown."""
    try:
        return await _handle(request, project_id).query(
            ProductionWorkflow.paused, rpc_timeout=timedelta(seconds=2)
        )
    except Exception:
        return None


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
    }


@app.get("/api/projects", dependencies=Guard)
async def list_projects() -> list[dict[str, Any]]:
    async with Session() as db:
        return [_summary(p) for p in await db.scalars(select(Project).order_by(Project.created_at.desc()))]


@app.post("/api/projects", status_code=201, dependencies=Guard)
async def create_project(
    title: Annotated[str, Form(min_length=1, max_length=80)],
    audience: Annotated[str, Form(min_length=1, max_length=80)],
    rights: Annotated[Literal["owned", "licensed", "public-domain"], Form()],
    file: UploadFile,
) -> dict[str, Any]:
    data = await file.read(sources.MAX_BYTES + 1)
    project_id, name = uuid.uuid4(), Path(file.filename or "").name
    if Path(name).suffix.lower() not in {".md", ".txt"}:
        raise HTTPException(415, "Only .md and .txt sources are supported right now")
    if len(data) > sources.MAX_BYTES:
        raise HTTPException(413, "The source is larger than 5 MB")
    # The server picks the stored name, so an uploaded name can never choose a path.
    path = settings.data_dir / "sources" / f"{hashlib.sha256(data).hexdigest()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    try:
        digest, cards = sources.parse_cards(path)
    except sources.SourceError as exc:
        raise HTTPException(422, str(exc)) from exc
    async with Session.begin() as db:
        project = Project(id=project_id, title=title, audience=audience)
        db.add(project)
        await db.flush()
        source = Source(
            project_id=project_id, revision=1, filename=name, sha256=digest, path=str(path), rights=rights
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
        db.add(Event(project_id=project_id, kind="ingest", message=f"Read {len(cards)} terms from {name}"))
    return {"id": project_id}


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
        "paused": await _paused(request, project_id) if project.stage == "rendering" else False,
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
    await _project(project_id)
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
    if body.kind != "final" and project.stage in {"planning", "storyboarding"}:
        raise HTTPException(409, "The storyboard pictures are not ready yet")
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
    try:
        await _handle(request, project_id).signal(ProductionWorkflow.changed)
    except RPCError:
        await store.log_event(project_id, "control", "Decision saved. Press Continue to resume production")


class VisualEdit(BaseModel):
    visual: Visual
    base_digest: str


class ExplanationEdit(BaseModel):
    # The same limits that the agent has, so every card keeps a similar length on screen.
    explanation: Annotated[str, StringConstraints(strip_whitespace=True, min_length=40, max_length=240)]
    base_digest: str


async def _edit_scene(
    request: Request, project_id: uuid.UUID, scene_id: str, base_digest: str, change: Callable[[Scene], Scene]
) -> dict[str, Any]:
    """Save a new storyboard revision. The new hash has no approvals, so old ones stop counting."""
    project = await _project(project_id)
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
