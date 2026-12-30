import asyncio
import logging

from temporalio.client import Client
from temporalio.worker import Worker

from . import activities, store
from .config import settings
from .workflow import ProductionWorkflow


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    await store.approve_samples()
    client = await Client.connect(settings.temporal_address)
    worker = Worker(
        client,
        task_queue=settings.task_queue,
        workflows=[ProductionWorkflow],
        activities=activities.ALL,
        max_concurrent_activities=80,  # waiting work holds a place; activities.py caps the real work
    )
    logging.info("worker ready on %s", settings.task_queue)
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
