"""Read models for the studio screens that look across projects. Nothing here starts or approves work."""

import asyncio
import shutil
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from . import learning, lesson, publish, render, sources, standard, store
from .auth import Guard
from .config import settings
from .db import Approval, Claim, Event, Export, Project, SceneRender, Session, Source, StoryboardRow
from .policy import ALLOWED, Provider
from .workflow import ProductionWorkflow

router = APIRouter(prefix="/api", dependencies=Guard)

WORKING = {"planning", "storyboarding", "rendering", "assembling"}


async def is_paused(request: Request, project_id: uuid.UUID) -> bool | None:
    """None means the workflow did not answer, which the studio shows as unknown."""
    try:
        handle = request.app.state.temporal.get_workflow_handle(f"production-{project_id}")
        return await handle.query(ProductionWorkflow.paused, rpc_timeout=timedelta(seconds=2))
    except Exception:
        return None


async def _paused_projects(request: Request, found: list["Snapshot"]) -> dict[uuid.UUID, bool | None]:
    ids = [s.project.id for s in found if s.project.stage == "rendering"]
    return dict(zip(ids, await asyncio.gather(*(is_paused(request, i) for i in ids)), strict=True))


@dataclass
class Snapshot:
    """The newest state of one project, without the large storyboard text."""

    project: Project
    updated_at: Any
    revision: int | None = None
    digest: str | None = None
    scenes: int = 0
    first_scene: str | None = None
    thumbnail: str | None = None
    warnings: int = 0
    blocking: int = 0
    export: Export | None = None
    source: Source | None = None
    decisions: dict[tuple[str, str], Approval] = field(default_factory=dict)
    renders: dict[str, int] = field(default_factory=dict)

    @property
    def current_export(self) -> Export | None:
        """None when the storyboard moved on after the video was made."""
        return self.export if self.export and self.export.storyboard_revision == self.revision else None

    def decision(self, kind: str) -> Approval | None:
        digest = self.digest
        if kind == "final":
            digest = self.current_export.digest if self.current_export else None
        return self.decisions.get((kind, digest)) if digest else None

    def approved(self, kind: str) -> bool:
        decision = self.decision(kind)
        return decision is not None and decision.decision == "approved"

    @property
    def pending(self) -> list[str]:
        if self.project.stage == "awaiting_plan_approval":
            return [k for k in ("screenplay", "storyboard") if not self.approved(k)]
        if self.project.stage == "awaiting_final_approval" and self.current_export:
            return [] if self.approved("final") else ["final"]
        return []

    def summary(self) -> dict[str, Any]:
        p = self.project
        return {
            "id": p.id,
            "title": p.title,
            "audience": p.audience,
            "stage": p.stage,
            "error": p.error,
            "demo": p.demo,
            "created_at": p.created_at,
            "updated_at": self.updated_at,
            "cover": p.cover_scene or self.first_scene,
            "revision": self.revision,
            "digest": self.digest,
            "thumbnail": self.thumbnail,
            "scenes": self.scenes,
            "rendered": self.renders.get("done", 0),
            "failed_scenes": self.renders.get("failed", 0),
            "has_video": self.export is not None,
            "youtube": youtube_state(p, self.export),
            "pending": self.pending,
            "source": self.source and self.source.filename,
        }


def youtube_state(project: Project, export: Export | None) -> dict[str, Any] | None:
    """What a person recorded. The studio never asks YouTube, so it cannot know if the video was removed."""
    if project.youtube_id is None:
        return None
    return {
        "url": publish.WATCH + project.youtube_id,
        "at": project.youtube_at,
        "outdated": export is not None and export.digest != project.youtube_digest,
    }


async def snapshots(db: AsyncSession) -> list[Snapshot]:
    touched = dict(
        (
            await db.execute(select(Event.project_id, func.max(Event.created_at)).group_by(Event.project_id))
        ).all()
    )
    found = {
        p.id: Snapshot(project=p, updated_at=touched.get(p.id, p.created_at))
        for p in await db.scalars(select(Project).order_by(Project.created_at.desc()))
    }
    scenes = StoryboardRow.content["scenes"]
    boards = select(
        StoryboardRow.project_id,
        StoryboardRow.revision,
        StoryboardRow.digest,
        func.jsonb_array_length(scenes),
        scenes[0]["id"].astext,
        StoryboardRow.content["package"]["thumbnail"].astext,
        StoryboardRow.findings,
    )
    for pid, revision, digest, count, first, words, findings in await db.execute(
        boards.ext(distinct_on(StoryboardRow.project_id)).order_by(
            StoryboardRow.project_id, StoryboardRow.revision.desc()
        )
    ):
        s, levels = found[pid], [f["severity"] for f in findings["items"]]
        s.revision, s.digest, s.scenes = revision, digest, count
        s.first_scene, s.thumbnail = first, words
        s.warnings, s.blocking = levels.count("warning"), levels.count("blocking")
    for export in await db.scalars(
        select(Export)
        .ext(distinct_on(Export.project_id))
        .order_by(Export.project_id, Export.created_at.desc())
    ):
        found[export.project_id].export = export
    for source in await db.scalars(
        select(Source).ext(distinct_on(Source.project_id)).order_by(Source.project_id, Source.revision.desc())
    ):
        found[source.project_id].source = source
    # Oldest first, so the newest decision on a hash is the one that stays.
    for a in await db.scalars(select(Approval).order_by(Approval.created_at)):
        found[a.project_id].decisions[a.kind, a.digest] = a
    counts = select(
        SceneRender.project_id, SceneRender.storyboard_revision, SceneRender.status, func.count()
    ).group_by(SceneRender.project_id, SceneRender.storyboard_revision, SceneRender.status)
    for pid, revision, status, count in await db.execute(counts):
        if found[pid].revision == revision:
            found[pid].renders[status] = count
    return list(found.values())


@router.get("/learning")
async def what_was_learned() -> learning.Learned:
    return await learning.learned()


@router.get("/projects")
async def list_projects(request: Request) -> list[dict[str, Any]]:
    async with Session() as db:
        found = await snapshots(db)
    paused = await _paused_projects(request, found)
    return [{**s.summary(), "paused": paused.get(s.project.id, False)} for s in found]


@router.get("/overview")
async def overview() -> dict[str, Any]:
    """Everything on the dashboard that is not already in the project list."""
    async with Session() as db:
        found = {s.project.id: s for s in await snapshots(db)}
        busy = [s for s in found.values() if s.project.stage == "rendering"]
        active = list(
            await db.scalars(
                select(SceneRender).where(
                    SceneRender.project_id.in_([s.project.id for s in busy]),
                    SceneRender.status == "rendering",
                )
            )
        )
        events = list(
            await db.scalars(select(Event).order_by(Event.created_at.desc(), Event.id.desc()).limit(60))
        )
    queue = [
        {
            "project_id": s.project.id,
            "title": s.project.title,
            "total": s.scenes,
            "done": s.renders.get("done", 0),
            "failed": s.renders.get("failed", 0),
            "waiting": max(0, s.scenes - sum(s.renders.values())),
            "active": [
                {"scene_id": r.scene_id, "done": r.frames_done, "total": r.frames_total}
                for r in active
                if r.project_id == s.project.id and r.storyboard_revision == s.revision
            ],
        }
        for s in sorted(busy, key=lambda s: store.render_rank(s.project))
    ]
    stages = [s.project.stage for s in found.values()]
    return {
        "counts": {
            "projects": len(found),
            "active": sum(stage in WORKING for stage in stages),
            "queued": sum(q["waiting"] for q in queue),
            "videos": sum(s.export is not None for s in found.values()),
            "stopped": stages.count("failed"),
            # A demo can be approved, but it never asks for attention.
            "pending": sum(len(s.pending) for s in found.values() if not s.project.demo),
        },
        "auto_approve": settings.auto_approve,
        "queue": queue,
        "events": [
            {
                "id": e.id,
                "kind": e.kind,
                "message": e.message,
                "at": e.created_at,
                "project_id": e.project_id,
                "title": found[e.project_id].project.title,
            }
            for e in events
        ],
    }


def _video_status(s: Snapshot) -> str:
    stage = s.project.stage
    if stage in {"failed", "cancelled"}:
        return "failed" if stage == "failed" else "stopped"
    if s.current_export:
        if s.approved("final"):
            return "approved"
        return "failed" if s.current_export.report.get("blocking") else "needs_review"
    return "in_progress"


@router.get("/videos")
async def list_videos(request: Request) -> list[dict[str, Any]]:
    """One entry per production that has started. `file` is null until a real file exists."""
    async with Session() as db:
        found = await snapshots(db)
    paused = await _paused_projects(request, found)
    items = []
    for s in found:
        made = s.export
        if s.project.stage == "created" and made is None:
            continue
        measured = made.report.get("measured", {}) if made else {}
        items.append(
            {
                **s.summary(),
                "paused": paused.get(s.project.id, False),
                "status": _video_status(s),
                "file": made
                and {
                    "digest": made.digest,
                    "revision": made.storyboard_revision,
                    "made_at": made.created_at,
                    "seconds": measured.get("seconds"),
                    "width": measured.get("width"),
                    "height": measured.get("height"),
                    "bytes": measured.get("bytes"),
                    "blocking": made.report.get("blocking", 0),
                    "outdated": s.current_export is None,
                    "preview": (Path(made.directory) / "preview-1080p.mp4").exists(),
                },
            }
        )
    return items


@router.get("/approvals")
async def approvals() -> dict[str, Any]:
    async with Session() as db:
        found = {s.project.id: s for s in await snapshots(db)}
        history = list(await db.scalars(select(Approval).order_by(Approval.created_at.desc()).limit(50)))
    waiting = []
    for s in sorted(found.values(), key=lambda s: s.project.demo):
        for kind in s.pending:
            last = s.decision(kind)
            waiting.append(
                {
                    **s.summary(),
                    "kind": kind,
                    "warnings": s.warnings if kind != "final" else 0,
                    "blocking": s.blocking
                    if kind != "final"
                    else (s.current_export.report.get("blocking", 0) if s.current_export else 0),
                    "changes_requested": last is not None and last.decision == "rejected",
                }
            )
    return {
        "waiting": waiting,
        "history": [
            {
                "id": a.id,
                "project_id": a.project_id,
                "title": found[a.project_id].project.title,
                "kind": a.kind,
                "decision": a.decision,
                "reviewer": a.reviewer,
                "note": a.note,
                "at": a.created_at,
                "digest": a.digest,
                "current": found[a.project_id].decision(a.kind) is not None
                and found[a.project_id].decision(a.kind).id == a.id,  # type: ignore[union-attr]
            }
            for a in history
        ],
    }


def _bytes(path: str) -> int | None:
    return Path(path).stat().st_size if Path(path).exists() else None


@router.get("/sources")
async def list_sources() -> list[dict[str, Any]]:
    counts = (
        select(
            Claim.source_id,
            func.count().label("terms"),
            func.count().filter(Claim.origin == "supplementary").label("added"),
        )
        .group_by(Claim.source_id)
        .subquery()
    )
    query = (
        select(Source, Project.title, Project.demo, counts.c.terms, counts.c.added)
        .join(Project, Project.id == Source.project_id)
        .outerjoin(counts, counts.c.source_id == Source.id)
        .order_by(Project.demo, Project.created_at.desc())
    )
    async with Session() as db:
        rows = (await db.execute(query)).all()
    return [
        {
            "id": s.id,
            "project_id": s.project_id,
            "project": title,
            "demo": demo,
            "filename": s.filename,
            "revision": s.revision,
            "rights": s.rights,
            "sha256": s.sha256,
            "created_at": s.created_at,
            "terms": terms or 0,
            "added": added or 0,
            "bytes": _bytes(s.path),
        }
        for s, title, demo, terms, added in rows
    ]


@router.get("/sources/{source_id}")
async def get_source(source_id: uuid.UUID) -> dict[str, Any]:
    """The terms by chapter, read again from the stored file so the line numbers are the real ones."""
    async with Session() as db:
        source = await db.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Source not found")
    try:
        digest, cards = await asyncio.to_thread(sources.parse_cards, Path(source.path))
    except (OSError, sources.SourceError) as exc:
        raise HTTPException(409, "The stored source file is missing or cannot be read") from exc
    chapters: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
    for c in cards:
        chapters[c.chapter, c.chapter_title].append(
            {
                "number": c.number,
                "term": c.term,
                "definition": c.definition,
                "line": c.evidence.line,
                "origin": c.evidence.origin,
            }
        )
    return {
        "id": source.id,
        "unchanged": digest == source.sha256,
        "chapters": [{"number": n, "title": t, "terms": terms} for (n, t), terms in chapters.items()],
    }


_COMPARED = ("title", "body", "explanation", "narration", "visual", "host")


def _changes(old: dict[str, Any], new: dict[str, Any]) -> list[dict[str, Any]]:
    before = {s["id"]: s for s in old["scenes"]}
    after = {s["id"]: s for s in new["scenes"]}
    changes = []
    for sid in dict.fromkeys([*after, *before]):
        a, b = before.get(sid), after.get(sid)
        title = (b or a or {}).get("title", sid)
        if a is None or b is None:
            changes.append(
                {"scene_id": sid, "title": title, "kind": "added" if a is None else "removed", "fields": []}
            )
            continue
        # Narration repeats the explanation, so it is listed only when it changed by itself.
        fields = [f for f in _COMPARED if a.get(f) != b.get(f)]
        if "explanation" in fields and "narration" in fields:
            fields.remove("narration")
        if fields:
            changes.append(
                {
                    "scene_id": sid,
                    "title": title,
                    "kind": "changed",
                    "fields": [{"name": f, "before": a.get(f), "after": b.get(f)} for f in fields],
                }
            )
    return changes


async def _known(db: AsyncSession, project_id: uuid.UUID) -> Project:
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    return project


@router.get("/projects/{project_id}/revisions")
async def revisions(project_id: uuid.UUID) -> list[dict[str, Any]]:
    """Every saved storyboard, newest first, each with what changed since the one before."""
    async with Session() as db:
        await _known(db, project_id)
        rows = list(
            await db.scalars(
                select(StoryboardRow)
                .where(StoryboardRow.project_id == project_id)
                .order_by(StoryboardRow.revision)
            )
        )
        approvals = list(
            await db.scalars(
                select(Approval).where(Approval.project_id == project_id).order_by(Approval.created_at)
            )
        )
    newest = {(a.kind, a.digest): a.decision for a in approvals}
    out = []
    for i, row in enumerate(rows):
        out.append(
            {
                "revision": row.revision,
                "digest": row.digest,
                "at": row.created_at,
                "scenes": len(row.content["scenes"]),
                "decisions": {
                    k: newest[k, row.digest]
                    for k in ("screenplay", "storyboard")
                    if (k, row.digest) in newest
                },
                "changes": _changes(rows[i - 1].content, row.content) if i else [],
            }
        )
    return out[::-1]


async def _finished(db: AsyncSession, project_id: uuid.UUID) -> list[SceneRender]:
    board = await store.latest_storyboard(db, project_id)
    if board is None:
        return []
    order = {s["id"]: i for i, s in enumerate(board.content["scenes"])}
    rows = await db.scalars(
        select(SceneRender).where(
            SceneRender.project_id == project_id,
            SceneRender.storyboard_revision == board.revision,
            SceneRender.status == "done",
        )
    )
    return sorted((r for r in rows if r.result), key=lambda r: order.get(r.scene_id, len(order)))


async def scene_file(project_id: uuid.UUID, scene_id: str, name: str) -> Path | None:
    """A file of a finished scene. The folder comes from the database and never from the request."""
    async with Session() as db:
        row = next((r for r in await _finished(db, project_id) if r.scene_id == scene_id), None)
    path = Path(row.result["directory"]) / name if row and row.result else None
    return path if path and path.exists() else None


@router.get("/projects/{project_id}/voice")
async def voice_tracks(project_id: uuid.UUID) -> list[dict[str, Any]]:
    async with Session() as db:
        await _known(db, project_id)
        rows = await _finished(db, project_id)
    return [
        {"scene_id": r.scene_id, "seconds": r.result["seconds"], "cues": r.result["cues"]}
        for r in rows
        if r.result
    ]


@router.get("/projects/{project_id}/scenes/{scene_id}/voice")
async def voice_file(project_id: uuid.UUID, scene_id: str) -> FileResponse:
    path = await scene_file(project_id, scene_id, "voice.wav")
    if path is None:
        raise HTTPException(404, "This scene has no recording yet")
    return FileResponse(path, media_type="audio/wav")


class Cover(BaseModel):
    scene_id: str


@router.put("/projects/{project_id}/cover", status_code=204)
async def set_cover(project_id: uuid.UUID, body: Cover) -> None:
    """The cover only changes how the studio shows a video, so it does not touch any approval."""
    async with Session.begin() as db:
        project = await _known(db, project_id)
        board = await store.latest_storyboard(db, project_id)
        scene = (
            next((s for s in board.content["scenes"] if s["id"] == body.scene_id), None) if board else None
        )
        if scene is None:
            raise HTTPException(404, "Scene not found")
        project.cover_scene = body.scene_id
        db.add(Event(project_id=project_id, kind="cover", message=f"Thumbnail set to “{scene['title']}”"))


class YouTube(BaseModel):
    url: str = Field(min_length=1, max_length=300)


@router.put("/projects/{project_id}/youtube", status_code=204)
async def record_upload(project_id: uuid.UUID, body: YouTube) -> None:
    """A person uploads the video and records the link here. Nothing is sent to YouTube."""
    video = publish.youtube_id(body.url)
    if video is None:
        raise HTTPException(422, "This is not a link to a YouTube video")
    async with Session.begin() as db:
        project = await _known(db, project_id)
        export = await store.latest_export(db, project_id)
        if export is None:
            raise HTTPException(409, "This project has no finished video yet")
        other = await db.scalar(
            select(Project.title).where(Project.youtube_id == video, Project.id != project_id).limit(1)
        )
        if other:
            raise HTTPException(409, f"This link already belongs to “{other}”")
        project.youtube_id, project.youtube_digest = video, export.digest
        project.youtube_at = func.now()
        db.add(Event(project_id=project_id, kind="youtube", message="Recorded as uploaded to YouTube"))


@router.delete("/projects/{project_id}/youtube", status_code=204)
async def forget_upload(project_id: uuid.UUID) -> None:
    async with Session.begin() as db:
        project = await _known(db, project_id)
        if project.youtube_id is None:
            return
        project.youtube_id = project.youtube_digest = project.youtube_at = None
        db.add(Event(project_id=project_id, kind="youtube", message="Marked as not on YouTube"))


def _folder_bytes(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) if path.exists() else 0


@router.get("/settings")
async def read_settings() -> dict[str, Any]:
    """Named fields only. The settings object also holds the token and the database password."""
    names = ("sources", "stills", "scenes", "exports", "models")
    sizes = await asyncio.gather(*(asyncio.to_thread(_folder_bytes, settings.data_dir / n) for n in names))
    return {
        "providers": [{"id": p.value, "allowed": p in ALLOWED} for p in Provider],
        "voice": {"name": settings.voice, "speed": settings.voice_speed},
        "host": {"name": settings.host_name, "role": settings.host_role},
        "render": {
            "width": render.MASTER[0],
            "height": render.MASTER[1],
            "fps": render.FPS,
            "samples": settings.render_samples,
            "parallel": settings.render_workers,
            "timeout_s": settings.render_timeout_s,
        },
        "agents": {"timeout_s": settings.agent_timeout_s},
        "auto_approve": settings.auto_approve,
        "storage": {
            "folder": str(settings.data_dir),
            "min_free_gb": settings.min_free_gb,
            "free_bytes": shutil.disk_usage(settings.data_dir).free,
            "folders": dict(zip(names, sizes, strict=True)),
        },
        "source_limit_bytes": sources.MAX_BYTES,
        "paste_limit": lesson.MAX_CHARS,
        "standard": standard.summary(),
    }
