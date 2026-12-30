"""Deleting a video must take its own files and leave everything that another project uses."""

import uuid

import pytest
from temporalio.service import RPCError, RPCStatusCode

from rendermind import activities, store
from rendermind.api import app
from rendermind.config import settings
from rendermind.db import Project, Session
from rendermind.schemas import Storyboard

from .conftest import SOURCE
from .test_api import client, project, upload  # noqa: F401

pytestmark = pytest.mark.usefixtures("database")


class Temporal:
    """Counts terminated workflows, or fails with the given status."""

    def __init__(self, status=None):
        self.status, self.ended = status, []

    def get_workflow_handle(self, wid):
        self.wid = wid
        return self

    async def terminate(self, reason):
        if self.status:
            raise RPCError("no", self.status, b"")
        self.ended.append(self.wid)


def folder(kind, name):
    path = settings.data_dir / kind / name
    path.mkdir(parents=True, exist_ok=True)
    (path / "file").write_text("x")
    return path


async def rendered(pid, key):
    result = {"key": key}
    await store.scene_progress(pid, 1, key, "done", 1, 1, result)


async def test_delete_removes_only_what_belongs_to_the_video(client, project):  # noqa: F811
    temporal = app.state.temporal = Temporal()
    other = uuid.UUID((await upload(client, data=SOURCE + "\n4. **Own** — Another card.")).json()["id"])
    await rendered(project, "only-mine")
    await rendered(project, "shared")
    await rendered(other, "shared")
    mine = [folder("scenes", "only-mine"), folder("exports", str(project)), folder("plans", str(project))]
    kept = [folder("scenes", "shared"), folder("exports", str(other)), folder("exports", "somebody-else")]
    # The other test projects share the standard scenes, so this one gets a scene of its own.
    async with Session() as db:
        content = (await store.latest_storyboard(db, project)).content
    content["scenes"][0]["title"] = f"Unique {project}"
    await store.add_storyboard(project, content, Storyboard.model_validate(content).digest(), [])
    async with Session() as db:
        board = Storyboard.model_validate((await store.latest_storyboard(db, project)).content)
        source = await store.latest_source(db, other)
    still = activities.still_path(board.scenes[0])
    still.parent.mkdir(parents=True, exist_ok=True)
    still.write_bytes(b"x")

    assert (await client.delete(f"/api/projects/{project}")).status_code == 204
    assert temporal.ended == [f"production-{project}"]
    assert not any(p.exists() for p in [*mine, still])
    assert all(p.exists() for p in kept)
    assert (settings.data_dir / "sources" / f"{source.sha256}.md").exists()
    assert (await client.get(f"/api/projects/{project}")).status_code == 404
    assert (await client.get(f"/api/projects/{other}")).status_code == 200
    assert (await client.delete(f"/api/projects/{project}")).status_code == 404


async def test_nothing_is_deleted_when_the_workflow_cannot_be_stopped(client, project):  # noqa: F811
    app.state.temporal = Temporal(RPCStatusCode.UNAVAILABLE)
    assert (await client.delete(f"/api/projects/{project}")).status_code == 503
    assert (await client.get(f"/api/projects/{project}")).status_code == 200


async def test_a_video_that_never_started_can_be_deleted(client, project):  # noqa: F811
    app.state.temporal = Temporal(RPCStatusCode.NOT_FOUND)
    assert (await client.delete(f"/api/projects/{project}")).status_code == 204


async def test_a_demo_leaves_the_sample_files(client, project):  # noqa: F811
    async with Session.begin() as db:
        (await db.get(Project, project)).demo = True
    export = folder("exports", str(project))
    assert (await client.delete(f"/api/projects/{project}")).status_code == 204
    assert export.exists()


async def test_delete_needs_the_token(client, project):  # noqa: F811
    client.headers.pop("Authorization")
    assert (await client.delete(f"/api/projects/{project}")).status_code == 401


async def test_a_long_lesson_becomes_a_series_by_itself(client):  # noqa: F811
    form = {"title": "Mini", "audience": "All", "rights": "owned"}
    lines = [f"{n}. **Term {n}** — A plain sentence that explains idea number {n}." for n in range(1, 13)]
    long = "# Long\n## Chapter 1: Basics\n" + "\n".join(lines) + "\n"
    planned = (await client.post("/api/lessons/parts", json={"text": long})).json()["parts"]
    assert sum(planned) == 12 and max(planned) - min(planned) <= 1
    made = (await client.post("/api/projects", data=form, files={"file": ("a.md", long)})).json()
    assert len(made["ids"]) == len(planned) > 1 and made["id"] == made["ids"][0]
    async with Session() as db:
        titles = [(await db.get(Project, uuid.UUID(i))).title for i in made["ids"]]
    assert titles == [f"Mini, part {n} of {len(planned)}" for n in range(1, len(planned) + 1)]
    listed = [p["title"] for p in (await client.get("/api/projects")).json()]
    assert listed[: len(planned)] == titles
    one = (await client.post("/api/projects", data=form, files={"file": ("a.md", SOURCE)})).json()
    assert len(one["ids"]) == 1
