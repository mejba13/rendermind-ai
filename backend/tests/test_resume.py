"""A production that stopped must not spend quota again on chapters that are already planned."""

import uuid

import pytest
from temporalio.exceptions import ApplicationError
from temporalio.testing import ActivityEnvironment

from rendermind import activities, agents, planner, store
from rendermind.policy import Provider
from rendermind.schemas import Network

from .test_api import client, upload  # noqa: F401

pytestmark = pytest.mark.usefixtures("database")
WORDS = "A plain example that a beginner can picture at once."


@pytest.fixture
async def pid(client):  # noqa: F811
    return (await upload(client)).json()["id"]


@pytest.fixture
def planned(monkeypatch):
    """Counts planning calls. The rest of the activity is real."""
    calls = []

    def plan(cards, total, record):
        calls.append([c.number for c in cards])
        return [planner.card_scene(c, Network(layers=[2, 2]), total, WORDS) for c in cards], []

    monkeypatch.setattr(planner, "plan_chapter", plan)
    return calls


def run(activity, *args):
    return ActivityEnvironment().run(activity, *args)


async def test_a_planned_chapter_is_reused_after_a_stop(pid, planned):
    first = await run(activities.plan_chapter, pid, 1)
    assert await run(activities.plan_chapter, pid, 1) == first
    assert planned == [[1, 2]]


async def test_a_storyboard_edited_by_a_person_survives_a_restart(pid, planned, client):  # noqa: F811
    plans = [await run(activities.plan_chapter, pid, c) for c in (1, 2)]
    await run(activities.save_storyboard, pid, plans)
    async with store.Session() as db:
        digest = (await store.latest_storyboard(db, uuid.UUID(pid))).digest
    edit = {"visual": {"type": "network", "layers": [6, 6]}, "base_digest": digest}
    saved = (await client.put(f"/api/projects/{pid}/scenes/card-001/visual", json=edit)).json()
    again = [await run(activities.plan_chapter, pid, c) for c in (1, 2)]
    assert await run(activities.save_storyboard, pid, again) == saved["revision"] == 2
    assert planned == [[1, 2], [3]]


async def test_a_signed_out_agent_stops_the_plan_before_any_call(pid, planned, monkeypatch):
    state = {Provider.CLAUDE_CLI: None, Provider.CODEX_CLI: "Run: codex login"}
    monkeypatch.setattr(agents, "readiness", lambda: state)
    with pytest.raises(ApplicationError, match="codex login"):
        await run(activities.list_chapters, pid)
    assert planned == []
