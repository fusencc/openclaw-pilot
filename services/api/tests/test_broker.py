import asyncio

import pytest

from insightpilot.broker import Job, MemoryBroker, RedisBroker


@pytest.mark.asyncio
async def test_memory_broker_round_trips_jobs():
    broker = MemoryBroker()
    await broker.enqueue(Job(kind="plan", task_id="t1"))
    assert await broker.dequeue() == Job(kind="plan", task_id="t1")


@pytest.mark.asyncio
async def test_memory_broker_round_trips_executor_results():
    broker = MemoryBroker()
    command = {"id": "c1", "tool": "capture_page"}
    pending = asyncio.create_task(broker.executor_command(command))
    received = await broker.next_executor_command()
    await broker.complete_executor_command("c1", {"ok": True, "data": "evidence"})
    assert received == command
    assert await pending == {"ok": True, "data": "evidence"}


class FakeRedis:
    def __init__(self):
        self.values: dict[str, list[str]] = {}
        self.closed = False

    async def lpush(self, key, value):
        self.values.setdefault(key, []).insert(0, value)

    async def brpop(self, key, timeout):
        values = self.values.get(key, [])
        return (key, values.pop()) if values else None

    async def expire(self, key, seconds):
        self.expiry = (key, seconds)

    async def ping(self):
        return True

    async def aclose(self):
        self.closed = True


@pytest.mark.asyncio
async def test_redis_broker_serializes_all_contracts():
    redis = FakeRedis()
    broker = RedisBroker.__new__(RedisBroker)
    broker.redis = redis

    await broker.enqueue(Job(kind="plan", task_id="t1"))
    assert await broker.dequeue() == Job(kind="plan", task_id="t1")
    assert await broker.dequeue() is None

    await redis.lpush(broker.EXECUTOR_QUEUE, '{"id":"incoming"}')
    assert await broker.next_executor_command() == {"id": "incoming"}
    assert await broker.next_executor_command() is None

    await redis.lpush("insightpilot:executor:result:c1", '{"ok":true}')
    assert await broker.executor_command({"id": "c1", "tool": "capture_page"}) == {"ok": True}

    await broker.complete_executor_command("c2", {"ok": False})
    assert redis.expiry == ("insightpilot:executor:result:c2", 60)
    assert await broker.ping() is True
    await broker.close()
    assert redis.closed is True

    with pytest.raises(TimeoutError):
        await broker.executor_command({"id": "missing"})
