"""Runs the real workflow on the local Temporal server. Agents and media are replaced; the rest is real."""

import asyncio
import uuid

import pytest
from temporalio import activity
from temporalio.client import Client, WorkflowFailureError
from temporalio.exceptions import ApplicationError
from temporalio.worker import Worker

from rendermind import activities
from rendermind.config import settings
from rendermind.workflow import ProductionWorkflow


class World:
    """Outside effects, counted so a repeated effect is visible."""

    def __init__(self):
        self.approved = None
        self.final = False
        self.stages, self.produced = [], []
        self.block = None
        self.plan_error = None

    def activities(self):
        @activity.defn(name="list_chapters")
        async def list_chapters(pid: str) -> list[int]:
            return [1]

        @activity.defn(name="plan_chapter")
        async def plan_chapter(pid: str, chapter: int) -> dict:
            if self.plan_error:
                raise ApplicationError(self.plan_error, type="AgentUnavailable", non_retryable=True)
            return {}

        @activity.defn(name="save_storyboard")
        async def save_storyboard(pid: str, plans: list[dict]) -> int:
            return 1

        @activity.defn(name="render_stills")
        async def render_stills(pid: str) -> None: ...

        @activity.defn(name="approved_revision")
        async def approved_revision(pid: str) -> int | None:
            return self.approved

        @activity.defn(name="scene_ids")
        async def scene_ids(pid: str, revision: int) -> list[str]:
            return ["a", "b", "c", "d"]

        @activity.defn(name="produce_scene")
        async def produce_scene(pid: str, revision: int, scene_id: str) -> float:
            if self.block and scene_id in ("c", "d"):
                while self.block:
                    activity.heartbeat()
                    await asyncio.sleep(0.05)
            self.produced.append(scene_id)
            return 1.0

        @activity.defn(name="assemble")
        async def assemble(pid: str, revision: int) -> str:
            return "digest"

        @activity.defn(name="final_approved")
        async def final_approved(pid: str, digest: str) -> bool:
            return self.final

        @activity.defn(name="set_stage")
        async def set_stage(pid: str, stage: str, message: str, error: str | None = None) -> None:
            self.stages.append((stage, error))

        found = [v for v in locals().values() if callable(v) and hasattr(v, "__temporal_activity_definition")]
        assert len(found) == len(activities.ALL)
        return found

    async def reach(self, stage):
        async with asyncio.timeout(15):
            while stage not in [s for s, _ in self.stages]:
                await asyncio.sleep(0.05)


@pytest.fixture
async def setup():
    client = await Client.connect(settings.temporal_address)
    queue = f"test-{uuid.uuid4()}"
    world = World()

    def worker():
        return Worker(client, task_queue=queue, workflows=[ProductionWorkflow], activities=world.activities())

    async def start():
        return await client.start_workflow(ProductionWorkflow.run, queue, id=queue, task_queue=queue)

    return world, worker, start


async def test_waits_for_people_at_both_gates(setup):
    world, worker, start = setup
    async with worker():
        run = await start()
        await world.reach("awaiting_plan_approval")
        await run.signal(ProductionWorkflow.changed)  # a signal alone must not open the gate
        await asyncio.sleep(0.5)
        assert world.produced == []
        world.approved = 1
        await run.signal(ProductionWorkflow.changed)
        await world.reach("awaiting_final_approval")
        assert sorted(world.produced) == ["a", "b", "c", "d"]
        world.final = True
        await run.signal(ProductionWorkflow.changed)
        assert await run.result() == "digest"


async def test_nobody_is_asked_when_both_approvals_are_there(setup):
    world, worker, start = setup
    world.final = True

    class Stages(list):
        def append(self, item):
            super().append(item)
            if item[0] == "awaiting_plan_approval":
                world.approved = 1

    world.stages = Stages()
    async with worker():
        run = await start()
        async with asyncio.timeout(15):
            assert await run.result() == "digest"
    assert sorted(world.produced) == ["a", "b", "c", "d"]


async def test_worker_restart_keeps_finished_scenes(setup):
    world, worker, start = setup
    world.approved, world.final, world.block = 1, True, True
    async with worker():
        run = await start()
        async with asyncio.timeout(15):
            while len(world.produced) < 2:
                await asyncio.sleep(0.05)
    world.block = False
    async with worker():
        assert await run.result() == "digest"
    assert world.produced.count("a") == world.produced.count("b") == 1
    assert set(world.produced) == {"a", "b", "c", "d"}


async def test_a_pause_holds_the_scenes_that_wait_in_line(setup, monkeypatch):
    world, worker, start = setup
    world.approved, world.final = 1, True
    line, first = activities.RenderQueue(1), asyncio.Event()

    async def place(project_id):
        return line.place((0,))

    async def produce(pid: str, revision: int, scene_id: str) -> float:
        async with activities._alive(), activities._running_place(uuid.uuid4()):
            world.produced.append(scene_id)
            await first.wait()
        return 1.0

    monkeypatch.setattr(activities, "_render_place", place)
    monkeypatch.setattr(activities, "PAUSE_CHECK", 0.05)
    known = [a for a in world.activities() if a.__name__ != "produce_scene"]
    monkeypatch.setattr(world, "activities", lambda: [*known, activity.defn(name="produce_scene")(produce)])
    async with worker():
        run = await start()
        async with asyncio.timeout(20):
            while not world.produced:
                await asyncio.sleep(0.05)
            await run.signal(ProductionWorkflow.pause)
            first.set()
            await asyncio.sleep(1.5)
            assert len(world.produced) == 1
            await run.signal(ProductionWorkflow.resume)
            assert await run.result() == "digest"
    assert sorted(world.produced) == ["a", "b", "c", "d"]


async def test_agent_outage_stops_with_a_clear_error(setup):
    world, worker, start = setup
    world.plan_error = "usage limit reached"
    async with worker():
        run = await start()
        with pytest.raises(WorkflowFailureError):
            await run.result()
    assert world.stages[-1] == ("failed", "AgentUnavailable: usage limit reached")


async def test_cancel_is_recorded(setup):
    world, worker, start = setup
    async with worker():
        run = await start()
        await world.reach("awaiting_plan_approval")
        await run.cancel()
        with pytest.raises(WorkflowFailureError):
            await run.result()
    assert world.stages[-1][0] == "cancelled"
