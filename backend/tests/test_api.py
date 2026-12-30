import httpx
import pytest

from rendermind import planner, sources, store
from rendermind.api import app
from rendermind.config import settings
from rendermind.db import Export, Session
from rendermind.schemas import Finding, Network

from .conftest import SOURCE

pytestmark = pytest.mark.usefixtures("database")
AUTH = {"Authorization": f"Bearer {'t' * 40}"}


class NoWorkflow:
    async def signal(self, *_):
        from temporalio.service import RPCError, RPCStatusCode

        raise RPCError("not found", RPCStatusCode.NOT_FOUND, b"")


class NoTemporal:
    def get_workflow_handle(self, _):
        return NoWorkflow()


@pytest.fixture
async def client():
    app.state.temporal = NoTemporal()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test", headers=AUTH
    ) as c:
        yield c


async def upload(client, name="a.md", data=SOURCE):
    form = {"title": "Mini", "audience": "Beginners", "rights": "owned"}
    return await client.post("/api/projects", data=form, files={"file": (name, data)})


@pytest.fixture
async def project(client):
    import uuid

    pid = uuid.UUID((await upload(client)).json()["id"])
    async with Session() as db:
        source = await store.latest_source(db, pid)
    digest, cards = sources.parse_cards(settings.data_dir / "sources" / f"{source.sha256}.md")
    board = planner.build_storyboard("Mini", digest, cards, {c.number: Network(layers=[2, 2]) for c in cards})
    await store.add_storyboard(pid, board.model_dump(mode="json"), board.digest(), [])
    return pid


async def decide(client, pid, kind, digest, decision="approved"):
    body = {"kind": kind, "digest": digest, "decision": decision, "reviewer": "Test Reviewer"}
    return (await client.post(f"/api/projects/{pid}/decisions/new", json=body)).status_code


async def test_requests_without_a_token_are_refused(client):
    client.headers.pop("Authorization")
    assert (await client.get("/api/projects")).status_code == 401
    assert (await client.post("/api/session", json={"token": "wrong"})).status_code == 401
    assert (await client.get("/api/projects", headers={"Host": "evil.example"})).status_code == 400


async def test_upload_rules(client):
    assert (await upload(client)).status_code == 201
    assert (await upload(client, name="a.exe")).status_code == 415
    assert (await upload(client, data="nothing")).status_code == 422
    assert (await upload(client, name="../../evil.md")).status_code == 201
    stored = {p.name for p in (settings.data_dir / "sources").iterdir()}
    assert not any("evil" in n for n in stored)


async def test_production_needs_both_plan_approvals(client, project):
    state = (await client.get(f"/api/projects/{project}")).json()
    digest = state["storyboard"]["digest"]
    assert await store.production_allowed(project) is None
    assert await decide(client, project, "screenplay", digest) == 201
    assert await store.production_allowed(project) is None
    assert await decide(client, project, "storyboard", digest) == 201
    assert await store.production_allowed(project) == 1
    assert await decide(client, project, "storyboard", digest, "rejected") == 201
    assert await store.production_allowed(project) is None


async def test_an_edit_revokes_approval_and_keeps_history(client, project):
    digest = (await client.get(f"/api/projects/{project}")).json()["storyboard"]["digest"]
    for kind in ("screenplay", "storyboard"):
        await decide(client, project, kind, digest)
    edit = {"visual": {"type": "network", "layers": [4, 4]}, "base_digest": digest}
    changed = await client.put(f"/api/projects/{project}/scenes/card-001/visual", json=edit)
    assert changed.json()["revision"] == 2
    assert await store.production_allowed(project) is None
    assert await decide(client, project, "storyboard", digest) == 409
    stale = await client.put(f"/api/projects/{project}/scenes/card-001/visual", json=edit)
    assert stale.status_code == 409


async def test_blocking_findings_stop_approval(client, project):
    board = (await client.get(f"/api/projects/{project}")).json()["storyboard"]
    bad = Finding(rule="fact-check", severity="blocking", message="wrong").model_dump()
    await store.add_storyboard(project, board["content"], "b" * 64, [bad])
    assert await decide(client, project, "storyboard", "b" * 64) == 409


async def test_final_approval_needs_the_exact_clean_file(client, project, tmp_path):
    assert await decide(client, project, "final", "c" * 64) == 409
    async with Session.begin() as db:
        db.add(
            Export(
                project_id=project,
                storyboard_revision=1,
                digest="c" * 64,
                directory=str(tmp_path),
                report={"blocking": 1},
            )
        )
    assert await decide(client, project, "final", "c" * 64) == 409
    async with Session.begin() as db:
        db.add(
            Export(
                project_id=project,
                storyboard_revision=1,
                digest="d" * 64,
                directory=str(tmp_path),
                report={"blocking": 0},
            )
        )
    assert await decide(client, project, "final", "c" * 64) == 409
    assert await decide(client, project, "final", "d" * 64) == 201
    assert await store.final_allowed(project, "d" * 64)


async def test_only_bundle_files_can_be_downloaded(client, project):
    for name in ("..%2F..%2F.env", "job.json"):
        assert (await client.get(f"/api/projects/{project}/files/{name}")).status_code == 404


async def test_plan_cannot_be_approved_before_its_pictures_exist(client, project):
    digest = (await client.get(f"/api/projects/{project}")).json()["storyboard"]["digest"]
    await store.set_stage(project, "storyboarding", "drawing")
    assert await decide(client, project, "storyboard", digest) == 409
    await store.set_stage(project, "awaiting_plan_approval", "ready")
    assert await decide(client, project, "storyboard", digest) == 201


WORDS = "Picture a child who learns to spot dogs after seeing many of them in the park."


async def test_explanation_edit_changes_only_the_teachers_words(client, project):
    before = (await client.get(f"/api/projects/{project}")).json()["storyboard"]
    url = f"/api/projects/{project}/scenes/card-001/explanation"
    short = await client.put(url, json={"explanation": "Too short", "base_digest": before["digest"]})
    assert short.status_code == 422
    saved = await client.put(url, json={"explanation": WORDS, "base_digest": before["digest"]})
    assert saved.json()["revision"] == 2
    board = (await client.get(f"/api/projects/{project}")).json()["storyboard"]
    old, new = (next(s for s in b["content"]["scenes"] if s["id"] == "card-001") for b in (before, board))
    assert new["narration"].endswith(WORDS)
    assert new["narration"].startswith("Machine Learning, or ML. ")
    assert (new["title"], new["body"], new["evidence"]) == (old["title"], old["body"], old["evidence"])
    title = url.replace("card-001", "title")
    refused = await client.put(title, json={"explanation": WORDS, "base_digest": board["digest"]})
    assert refused.status_code == 409


async def test_an_edit_keeps_what_the_fact_checker_said(client, project):
    board = (await client.get(f"/api/projects/{project}")).json()["storyboard"]
    bad = Finding(rule="fact-check", severity="blocking", message="Wrong idea.", scene_id="card-001")
    await store.add_storyboard(project, board["content"], "b" * 64, [bad.model_dump()])
    digest = "b" * 64
    for layers in ([4, 4], [5, 5]):
        edit = {"visual": {"type": "network", "layers": layers}, "base_digest": digest}
        digest = (await client.put(f"/api/projects/{project}/scenes/card-001/visual", json=edit)).json()[
            "digest"
        ]
        found = (await client.get(f"/api/projects/{project}")).json()["storyboard"]["findings"]
        mine = [f for f in found if f["scene_id"] == "card-001"]
        assert [(f["rule"], f["severity"]) for f in mine] == [("edited", "warning")]
        assert "Wrong idea." in mine[0]["message"]


async def test_scenes_cannot_change_while_they_render(client, project):
    digest = (await client.get(f"/api/projects/{project}")).json()["storyboard"]["digest"]
    await store.set_stage(project, "rendering", "go")
    edit = {"visual": {"type": "network", "layers": [4, 4]}, "base_digest": digest}
    assert (await client.put(f"/api/projects/{project}/scenes/card-001/visual", json=edit)).status_code == 409
    assert (await client.get(f"/api/projects/{project}")).json()["paused"] is None
