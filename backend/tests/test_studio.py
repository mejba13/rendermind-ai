"""The screens that look across projects must agree with the database and never reveal a secret."""

import json
import uuid

import pytest

from rendermind import activities, demo, planner, publish, sources, store, studio
from rendermind.config import settings
from rendermind.db import Export, Project, Session
from rendermind.produce import sha256
from rendermind.schemas import Finding, Network, Storyboard

from .conftest import EXPLANATION, SOURCE
from .test_api import WORDS, client, decide, project, upload  # noqa: F401

pytestmark = pytest.mark.usefixtures("database")


async def get(client, path):  # noqa: F811
    response = await client.get(f"/api{path}")
    assert response.status_code == 200, response.text
    return response.json()


async def find(client, path, pid):  # noqa: F811
    return next(p for p in await get(client, path) if p["id"] == str(pid))


async def add_export(pid, folder, revision=1, blocking=0):
    digest = uuid.uuid4().hex * 2
    async with Session.begin() as db:
        db.add(
            Export(
                project_id=pid,
                storyboard_revision=revision,
                digest=digest,
                directory=str(folder),
                report={"blocking": blocking, "measured": {"seconds": 12.5, "width": 3840, "height": 2160}},
            )
        )
    return digest


async def finish_scene(pid, folder, scene_id="card-001"):
    folder.mkdir(exist_ok=True)
    (folder / "voice.wav").write_bytes(b"RIFF")
    (folder / "poster.jpg").write_bytes(b"poster")
    result = {
        "key": "fake",
        "directory": str(folder),
        "seconds": 2.0,
        "cues": [{"start": 0, "end": 1, "text": "Hi"}],
    }
    await store.scene_progress(pid, 1, scene_id, "done", 60, 60, result)


@pytest.mark.parametrize("path", ["/overview", "/videos", "/approvals", "/sources", "/settings", "/projects"])
async def test_every_screen_needs_the_token(client, path):  # noqa: F811
    client.headers.pop("Authorization")
    assert (await client.get(f"/api{path}")).status_code == 401


async def test_settings_never_contain_a_secret(client):  # noqa: F811
    text = json.dumps(await get(client, "/settings"))
    assert settings.api_token.get_secret_value() not in text
    assert settings.db_password.get_secret_value() not in text
    providers = {p["id"]: p["allowed"] for p in json.loads(text)["providers"]}
    assert providers["claude_cli"] and not providers["anthropic_api"] and not providers["elevenlabs_api"]


async def test_pending_follows_the_gates(client, project):  # noqa: F811
    await store.set_stage(project, "awaiting_plan_approval", "ready")
    row = await find(client, "/projects", project)
    assert (row["pending"], row["scenes"], row["cover"]) == (["screenplay", "storyboard"], 7, "title")
    await decide(client, project, "screenplay", row["digest"])
    await decide(client, project, "storyboard", row["digest"], "rejected")
    waiting = [w for w in (await get(client, "/approvals"))["waiting"] if w["id"] == str(project)]
    assert [(w["kind"], w["changes_requested"]) for w in waiting] == [("storyboard", True)]
    history = [h for h in (await get(client, "/approvals"))["history"] if h["project_id"] == str(project)]
    assert [(h["kind"], h["current"]) for h in history] == [("storyboard", True), ("screenplay", True)]


async def test_overview_counts_only_work_that_is_left(client, project):  # noqa: F811
    await store.set_stage(project, "rendering", "go")
    await store.scene_progress(project, 1, "title", "done", 90, 90)
    await store.scene_progress(project, 1, "card-001", "rendering", 10, 90)
    queue = next(q for q in (await get(client, "/overview"))["queue"] if q["project_id"] == str(project))
    assert (queue["total"], queue["done"], queue["waiting"]) == (7, 1, 5)
    assert queue["active"] == [{"scene_id": "card-001", "done": 10, "total": 90}]


async def test_video_status(client, project, tmp_path):  # noqa: F811
    assert str(project) not in {v["id"] for v in await get(client, "/videos")}
    await store.set_stage(project, "planning", "go")
    video = await find(client, "/videos", project)
    assert (video["status"], video["file"]) == ("in_progress", None)
    await add_export(project, tmp_path, blocking=1)
    assert (await find(client, "/videos", project))["status"] == "failed"
    digest = await add_export(project, tmp_path)
    await store.set_stage(project, "awaiting_final_approval", "look")
    video = await find(client, "/videos", project)
    assert (video["status"], video["pending"], video["file"]["seconds"]) == ("needs_review", ["final"], 12.5)
    await decide(client, project, "final", digest)
    assert (await find(client, "/videos", project))["status"] == "approved"


async def test_an_old_video_does_not_count_for_a_new_storyboard(client, project, tmp_path):  # noqa: F811
    digest = await add_export(project, tmp_path)
    await decide(client, project, "final", digest)
    base = (await get(client, f"/projects/{project}"))["storyboard"]["digest"]
    edit = {"explanation": WORDS, "base_digest": base}
    assert (
        await client.put(f"/api/projects/{project}/scenes/card-001/explanation", json=edit)
    ).status_code == 200
    video = await find(client, "/videos", project)
    assert video["file"]["outdated"] and video["status"] == "in_progress"


async def test_revisions_show_what_changed(client, project):  # noqa: F811
    base = (await get(client, f"/projects/{project}"))["storyboard"]["digest"]
    edit = {"explanation": WORDS, "base_digest": base}
    await client.put(f"/api/projects/{project}/scenes/card-001/explanation", json=edit)
    new, old = await get(client, f"/projects/{project}/revisions")
    assert (new["revision"], old["changes"]) == (2, [])
    [change] = new["changes"]
    assert change["scene_id"] == "card-001"
    assert [(f["name"], f["after"]) for f in change["fields"]] == [("explanation", WORDS)]


async def test_cover_must_be_a_scene_and_keeps_approvals(client, project):  # noqa: F811
    digest = (await get(client, f"/projects/{project}"))["storyboard"]["digest"]
    for kind in ("screenplay", "storyboard"):
        await decide(client, project, kind, digest)
    url = f"/api/projects/{project}/cover"
    assert (await client.put(url, json={"scene_id": "../x"})).status_code == 404
    assert (await client.put(url, json={"scene_id": "card-002"})).status_code == 204
    assert (await find(client, "/projects", project))["cover"] == "card-002"
    assert await store.production_allowed(project) == 1


async def test_voice_and_still_come_from_the_finished_scene(client, project, tmp_path):  # noqa: F811
    base = f"/api/projects/{project}/scenes/card-001"
    assert (await client.get(f"{base}/voice")).status_code == 404
    assert (await client.get(f"{base}/still")).status_code == 404
    await finish_scene(project, tmp_path / "scene")
    assert (await client.get(f"{base}/voice")).content == b"RIFF"
    async with Session() as db:
        board = Storyboard.model_validate((await store.latest_storyboard(db, project)).content)
    newer = activities.still_path(next(s for s in board.scenes if s.id == "card-001"))
    newer.parent.mkdir(parents=True, exist_ok=True)
    newer.write_bytes(b"a picture from a newer template")
    assert (await client.get(f"{base}/still")).content == b"poster"
    newer.unlink()
    [track] = await get(client, f"/projects/{project}/voice")
    assert (track["scene_id"], track["cues"][0]["text"]) == ("card-001", "Hi")


async def test_source_terms_keep_their_real_lines(client):  # noqa: F811
    pid = (await upload(client)).json()["id"]
    row = next(s for s in await get(client, "/sources") if s["project_id"] == pid)
    assert (row["terms"], row["added"]) == (3, 0)
    detail = await get(client, f"/sources/{row['id']}")
    assert detail["unchanged"] and [c["title"] for c in detail["chapters"]] == ["Basics", "More"]
    for chapter in detail["chapters"]:
        for term in chapter["terms"]:
            assert term["term"] in SOURCE.splitlines()[term["line"] - 1]


@pytest.fixture
async def sample(tmp_path):
    """A small bundle with the same files that a real production leaves behind."""
    data = settings.data_dir
    stored = data / "sources" / "x.md"
    stored.parent.mkdir(exist_ok=True)
    stored.write_text(SOURCE)
    digest, cards = sources.parse_cards(stored)
    stored.rename(data / "sources" / f"{digest}.md")
    board = planner.build_storyboard(
        "Mini",
        digest,
        cards,
        {c.number: Network(layers=[2, 2]) for c in cards},
        {c.number: EXPLANATION for c in cards},
    )
    folder, scene = data / "exports" / "host-sample", data / "scenes" / "key"
    folder.mkdir(parents=True, exist_ok=True)
    scene.mkdir(parents=True, exist_ok=True)
    (folder / "video.mp4").write_bytes(b"video")
    (folder / "storyboard.json").write_text(board.model_dump_json())
    report = {
        "scene_keys": ["key"],
        "video_sha256": sha256(folder / "video.mp4"),
        "blocking": 0,
        "measured": {},
    }
    (folder / "qa-report.json").write_text(json.dumps(report))
    result = {
        "scene_id": "title",
        "key": "fake",
        "frames": 30,
        "seconds": 1.0,
        "directory": str(scene),
        "cues": [],
    }
    (scene / "result.json").write_text(json.dumps(result))
    yield folder
    await demo.remove()


async def test_demo_is_marked_read_only_and_removable(client, project, sample):  # noqa: F811
    found = demo.read("host-sample")
    assert await demo.add("host-sample", found) and not await demo.add("host-sample", found)
    pid = demo._id("host-sample")
    row = await find(client, "/projects", pid)
    assert row["demo"] and row["pending"] == ["final"]
    assert (await client.post(f"/api/projects/{pid}/start")).status_code == 409
    assert await decide(client, pid, "screenplay", row["digest"]) == 409
    assert await decide(client, pid, "final", found["report"]["video_sha256"]) == 201
    assert (await find(client, "/videos", pid))["status"] == "approved"
    assert await demo.remove() == 1
    async with Session() as db:
        assert await db.get(Project, project) is not None
    assert (sample / "video.mp4").exists()


async def test_demo_refuses_a_video_that_does_not_match_its_report(sample):
    (sample / "video.mp4").write_bytes(b"other")
    assert demo.read("host-sample") is None
    assert demo.read("phase0-sample") is None


def test_changes_list_added_and_removed_scenes():
    old, new = {"scenes": [{"id": "a", "title": "A"}]}, {"scenes": [{"id": "b", "title": "B"}]}
    assert [(c["scene_id"], c["kind"]) for c in studio._changes(old, new)] == [
        ("b", "added"),
        ("a", "removed"),
    ]


async def test_blocking_findings_are_counted(client, project):  # noqa: F811
    board = (await get(client, f"/projects/{project}"))["storyboard"]
    bad = Finding(rule="fact-check", severity="blocking", message="wrong").model_dump()
    await store.add_storyboard(project, board["content"], "e" * 64, [bad])
    await store.set_stage(project, "awaiting_plan_approval", "ready")
    waiting = [w for w in (await get(client, "/approvals"))["waiting"] if w["id"] == str(project)]
    assert {w["blocking"] for w in waiting} == {1}


@pytest.mark.parametrize(
    "link",
    [
        "https://youtu.be/GRG7lR-0GXc?si=abc",
        "https://www.youtube.com/watch?list=PL1&v=GRG7lR-0GXc",
        "https://m.youtube.com/watch?v=GRG7lR-0GXc",
        "https://youtube.com/shorts/GRG7lR-0GXc",
        " https://studio.youtube.com/video/GRG7lR-0GXc/edit ",
    ],
)
def test_every_kind_of_youtube_link_names_the_same_video(link):
    assert publish.youtube_id(link) == "GRG7lR-0GXc"


@pytest.mark.parametrize(
    "link",
    [
        "GRG7lR-0GXc",
        "javascript:alert(1)//youtu.be/GRG7lR-0GXc",
        "https://youtube.com.evil.example/watch?v=GRG7lR-0GXc",
        "https://youtube.com/playlist?list=PL1",
        "https://youtu.be/short",
        "https://[bad",
    ],
)
def test_other_links_are_refused(link):
    assert publish.youtube_id(link) is None


async def test_the_studio_remembers_which_file_is_on_youtube(client, project, tmp_path):  # noqa: F811
    path, body = f"/api/projects/{project}/youtube", {"url": f"https://youtu.be/{uuid.uuid4().hex[:11]}"}
    assert (await client.put(path, json=body)).status_code == 409  # there is no video to upload yet
    await add_export(project, tmp_path)
    await store.set_stage(project, "awaiting_final_approval", "look")
    assert (await find(client, "/videos", project))["youtube"] is None
    assert (await client.put(path, json={"url": "https://example.com"})).status_code == 422
    assert (await client.put(path, json=body)).status_code == 204
    video = await find(client, "/videos", project)
    assert video["youtube"]["url"].endswith(body["url"][-11:]) and not video["youtube"]["outdated"]
    await add_export(project, tmp_path)
    assert (await find(client, "/videos", project))["youtube"]["outdated"]
    assert (await get(client, f"/projects/{project}"))["youtube"]["outdated"]
    assert (await client.delete(path)).status_code == 204
    assert (await find(client, "/videos", project))["youtube"] is None


async def test_one_link_belongs_to_one_video(client, project, tmp_path):  # noqa: F811
    await add_export(project, tmp_path)
    body = {"url": f"https://youtu.be/{uuid.uuid4().hex[:11]}"}
    async with Session.begin() as db:
        db.add(Project(title="First", audience="x", youtube_id=body["url"][-11:]))
    assert (await client.put(f"/api/projects/{project}/youtube", json=body)).status_code == 409
