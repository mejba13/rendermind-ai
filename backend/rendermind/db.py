"""PostgreSQL holds the authoritative metadata. Large media stays on disk."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, false, func
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import NullPool

from .config import settings

# NullPool: Temporal activities and the API may use different event loops.
engine = create_async_engine(settings.database_url, poolclass=NullPool)
Session = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSONB, datetime: TIMESTAMP(timezone=True)}


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def _now() -> Mapped[datetime]:
    return mapped_column(server_default=func.now())


def _project() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[uuid.UUID] = _id()
    title: Mapped[str]
    audience: Mapped[str]
    stage: Mapped[str] = mapped_column(default="created")
    error: Mapped[str | None]
    demo: Mapped[bool] = mapped_column(default=False, server_default=false())
    cover_scene: Mapped[str | None]
    youtube_id: Mapped[str | None]
    youtube_digest: Mapped[str | None]
    youtube_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = _now()


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (UniqueConstraint("project_id", "revision"),)
    id: Mapped[uuid.UUID] = _id()
    project_id: Mapped[uuid.UUID] = _project()
    revision: Mapped[int]
    filename: Mapped[str]
    sha256: Mapped[str]
    path: Mapped[str]
    rights: Mapped[str]
    created_at: Mapped[datetime] = _now()


class Claim(Base):
    __tablename__ = "claims"
    id: Mapped[uuid.UUID] = _id()
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    number: Mapped[int]
    term: Mapped[str]
    text: Mapped[str]
    line: Mapped[int]
    origin: Mapped[str]


class StoryboardRow(Base):
    __tablename__ = "storyboards"
    __table_args__ = (UniqueConstraint("project_id", "revision"),)
    id: Mapped[uuid.UUID] = _id()
    project_id: Mapped[uuid.UUID] = _project()
    revision: Mapped[int]
    digest: Mapped[str]
    content: Mapped[dict[str, Any]]
    findings: Mapped[dict[str, Any]]
    created_at: Mapped[datetime] = _now()


class AgentAttempt(Base):
    __tablename__ = "agent_attempts"
    id: Mapped[uuid.UUID] = _id()
    project_id: Mapped[uuid.UUID] = _project()
    role: Mapped[str]
    provider: Mapped[str]
    model: Mapped[str | None]
    seconds: Mapped[float]
    outcome: Mapped[str]
    usage: Mapped[dict[str, Any] | None]
    output: Mapped[dict[str, Any]]
    created_at: Mapped[datetime] = _now()


class SceneRender(Base):
    __tablename__ = "scene_renders"
    __table_args__ = (UniqueConstraint("project_id", "storyboard_revision", "scene_id"),)
    id: Mapped[uuid.UUID] = _id()
    project_id: Mapped[uuid.UUID] = _project()
    storyboard_revision: Mapped[int]
    scene_id: Mapped[str]
    status: Mapped[str]
    frames_done: Mapped[int] = mapped_column(default=0)
    frames_total: Mapped[int] = mapped_column(default=0)
    result: Mapped[dict[str, Any] | None]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class Export(Base):
    __tablename__ = "exports"
    id: Mapped[uuid.UUID] = _id()
    project_id: Mapped[uuid.UUID] = _project()
    storyboard_revision: Mapped[int]
    digest: Mapped[str]
    directory: Mapped[str]
    report: Mapped[dict[str, Any]]
    created_at: Mapped[datetime] = _now()


class Approval(Base):
    """An approval names one exact artifact hash, so changed work is never covered by an old approval."""

    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint("kind in ('screenplay', 'storyboard', 'final')"),
        CheckConstraint("decision in ('approved', 'rejected')"),
        Index("ix_approvals_lookup", "project_id", "kind", "digest"),
    )
    id: Mapped[uuid.UUID] = _id()
    project_id: Mapped[uuid.UUID] = _project()
    kind: Mapped[str]
    decision: Mapped[str]
    digest: Mapped[str]
    reviewer: Mapped[str]
    note: Mapped[str] = mapped_column(default="")
    created_at: Mapped[datetime] = _now()


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[uuid.UUID] = _project()
    kind: Mapped[str]
    message: Mapped[str]
    created_at: Mapped[datetime] = _now()
