"""Durable production workflow. Signals only wake it up; the database decides what is approved."""

import asyncio
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, is_cancelled_exception

with workflow.unsafe.imports_passed_through():
    from . import activities as act

QUICK = {"start_to_close_timeout": timedelta(seconds=30), "retry_policy": RetryPolicy(maximum_attempts=5)}
SLOW = {"heartbeat_timeout": timedelta(seconds=40), "retry_policy": RetryPolicy(maximum_attempts=3)}

# Includes the time spent waiting for a free slot behind other videos. The heartbeat catches a dead worker.
WAITS = timedelta(days=7)


@workflow.defn
class ProductionWorkflow:
    def __init__(self) -> None:
        self._woken = False
        self._paused = False

    @workflow.signal
    def changed(self) -> None:
        self._woken = True

    @workflow.signal
    def pause(self) -> None:
        self._paused = True

    @workflow.signal
    def resume(self) -> None:
        self._paused = False

    @workflow.query
    def paused(self) -> bool:
        return self._paused

    async def _wait_for_change(self) -> None:
        await workflow.wait_condition(lambda: self._woken)
        self._woken = False

    async def _draw(self, pid: str) -> None:
        await workflow.execute_activity(act.render_stills, pid, start_to_close_timeout=WAITS, **SLOW)

    async def _stage(self, pid: str, stage: str, message: str, error: str | None = None) -> None:
        await workflow.execute_activity(act.set_stage, args=[pid, stage, message, error], **QUICK)

    @workflow.run
    async def run(self, pid: str) -> str:
        try:
            return await self._produce(pid)
        except ActivityError as exc:
            if is_cancelled_exception(exc):
                await asyncio.shield(self._stage(pid, "cancelled", "Production was cancelled"))
                raise
            cause = str(exc.cause or exc)
            await self._stage(pid, "failed", "Production stopped", cause)
            raise
        except asyncio.CancelledError:
            await asyncio.shield(self._stage(pid, "cancelled", "Production was cancelled"))
            raise

    async def _produce(self, pid: str) -> str:
        revision = await workflow.execute_activity(act.approved_revision, pid, **QUICK)
        if revision is None:
            chapters = await workflow.execute_activity(act.list_chapters, pid, **QUICK)
            plans = []
            # Three chapters at a time keeps subscription use steady.
            for i in range(0, len(chapters), 3):
                plans += await asyncio.gather(
                    *(
                        workflow.execute_activity(
                            act.plan_chapter,
                            args=[pid, c],
                            start_to_close_timeout=WAITS,
                            **SLOW,
                        )
                        for c in chapters[i : i + 3]
                    )
                )
            await workflow.execute_activity(act.save_storyboard, args=[pid, plans], **QUICK)
            await self._stage(pid, "storyboarding", "Rendering storyboard pictures")
            await self._draw(pid)
            await self._stage(pid, "awaiting_plan_approval", "Screenplay and storyboard need your approval")
            if workflow.patched("automatic-approval"):
                revision = await workflow.execute_activity(act.approved_revision, pid, **QUICK)
            while revision is None:
                await self._wait_for_change()
                await self._draw(pid)
                revision = await workflow.execute_activity(act.approved_revision, pid, **QUICK)

        await self._stage(pid, "rendering", "Rendering scenes in 4K")
        ids = await workflow.execute_activity(act.scene_ids, args=[pid, revision], **QUICK)
        slots = asyncio.Semaphore(3)  # two render, one waits, so the next video cannot slip in between

        async def scene(sid: str) -> None:
            async with slots:
                await workflow.wait_condition(lambda: not self._paused)
                await workflow.execute_activity(
                    act.produce_scene,
                    args=[pid, revision, sid],
                    start_to_close_timeout=WAITS,
                    **SLOW,
                )

        await asyncio.gather(*(scene(sid) for sid in ids))
        await self._stage(pid, "assembling", "Joining scenes and checking the real file")
        digest = await workflow.execute_activity(
            act.assemble, args=[pid, revision], start_to_close_timeout=timedelta(hours=2), **SLOW
        )
        await self._stage(pid, "awaiting_final_approval", "The video needs your final approval")
        while not await workflow.execute_activity(act.final_approved, args=[pid, digest], **QUICK):
            await self._wait_for_change()
        await self._stage(pid, "approved", "Approved and ready to export")
        return digest
