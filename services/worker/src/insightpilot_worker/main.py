from __future__ import annotations

import asyncio
import signal

import structlog

from insightpilot.broker import RedisBroker
from insightpilot.config import get_settings
from insightpilot.database import Database
from insightpilot.providers import build_providers
from insightpilot.runtime import process_job

logger = structlog.get_logger()


async def run() -> None:
    settings = get_settings()
    database = Database(settings)
    broker = RedisBroker(settings.redis_url)
    chat_provider, embedding_provider = build_providers(settings)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signal_name in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signal_name, stop.set)

    await database.create_schema()
    logger.info("worker_started")
    try:
        while not stop.is_set():
            job = await broker.dequeue(timeout=1)
            if not job:
                continue
            try:
                await process_job(
                    job,
                    database=database,
                    broker=broker,
                    settings=settings,
                    chat_provider=chat_provider,
                    embedding_provider=embedding_provider,
                )
            except Exception:
                logger.exception("job_failed", task_id=job.task_id, kind=job.kind)
    finally:
        await broker.close()
        await database.dispose()
        logger.info("worker_stopped")


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
