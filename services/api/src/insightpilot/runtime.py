from __future__ import annotations

from .broker import Broker, Job
from .config import Settings
from .database import Database
from .orchestrator import ResearchOrchestrator
from .providers import ChatProvider, EmbeddingProvider
from .repository import Repository


async def process_job(
    job: Job,
    *,
    database: Database,
    broker: Broker,
    settings: Settings,
    chat_provider: ChatProvider,
    embedding_provider: EmbeddingProvider,
) -> None:
    async with database.sessions() as session:
        orchestrator = ResearchOrchestrator(
            repository=Repository(session),
            broker=broker,
            settings=settings,
            chat_provider=chat_provider,
            embedding_provider=embedding_provider,
        )
        if job.kind == "plan":
            await orchestrator.plan(job.task_id)
        elif job.kind == "run":
            await orchestrator.run(job.task_id)
        else:
            raise ValueError(f"Unknown job kind: {job.kind}")
