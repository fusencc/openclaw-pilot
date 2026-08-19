from contextlib import asynccontextmanager

import pytest

from insightpilot.broker import Job
from insightpilot.runtime import process_job


class FakeDatabase:
    @asynccontextmanager
    async def sessions(self):
        yield object()


@pytest.mark.asyncio
@pytest.mark.parametrize(("kind", "method"), [("plan", "plan"), ("run", "run")])
async def test_process_job_dispatches_to_orchestrator(monkeypatch, kind, method):
    calls = []

    class FakeOrchestrator:
        def __init__(self, **_kwargs):
            pass

        async def plan(self, task_id):
            calls.append(("plan", task_id))

        async def run(self, task_id):
            calls.append(("run", task_id))

    monkeypatch.setattr("insightpilot.runtime.ResearchOrchestrator", FakeOrchestrator)
    monkeypatch.setattr("insightpilot.runtime.Repository", lambda _session: object())
    await process_job(
        Job(kind=kind, task_id="t1"),
        database=FakeDatabase(),
        broker=object(),
        settings=object(),
        chat_provider=object(),
        embedding_provider=object(),
    )
    assert calls == [(method, "t1")]


@pytest.mark.asyncio
async def test_process_job_rejects_unknown_job(monkeypatch):
    class FakeOrchestrator:
        def __init__(self, **_kwargs):
            pass

    monkeypatch.setattr("insightpilot.runtime.ResearchOrchestrator", FakeOrchestrator)
    monkeypatch.setattr("insightpilot.runtime.Repository", lambda _session: object())
    with pytest.raises(ValueError, match="Unknown job kind"):
        await process_job(
            Job(kind="unknown", task_id="t1"),
            database=FakeDatabase(),
            broker=object(),
            settings=object(),
            chat_provider=object(),
            embedding_provider=object(),
        )
