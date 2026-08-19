from __future__ import annotations

import asyncio
import json
from dataclasses import asdict, dataclass

from redis.asyncio import Redis


@dataclass(slots=True)
class Job:
    kind: str
    task_id: str


class Broker:
    async def enqueue(self, job: Job) -> None:
        raise NotImplementedError

    async def dequeue(self, timeout: int = 1) -> Job | None:
        raise NotImplementedError

    async def executor_command(self, command: dict, timeout: int = 45) -> dict:
        raise NotImplementedError

    async def next_executor_command(self, timeout: int = 1) -> dict | None:
        raise NotImplementedError

    async def complete_executor_command(self, command_id: str, result: dict) -> None:
        raise NotImplementedError

    async def ping(self) -> bool:
        raise NotImplementedError

    async def close(self) -> None:
        raise NotImplementedError


class RedisBroker(Broker):
    JOB_QUEUE = "insightpilot:jobs"
    EXECUTOR_QUEUE = "insightpilot:executor:commands"

    def __init__(self, url: str):
        self.redis = Redis.from_url(url, decode_responses=True)

    async def enqueue(self, job: Job) -> None:
        await self.redis.lpush(self.JOB_QUEUE, json.dumps(asdict(job)))

    async def dequeue(self, timeout: int = 1) -> Job | None:
        item = await self.redis.brpop(self.JOB_QUEUE, timeout=timeout)
        return Job(**json.loads(item[1])) if item else None

    async def executor_command(self, command: dict, timeout: int = 45) -> dict:
        result_key = f"insightpilot:executor:result:{command['id']}"
        await self.redis.lpush(self.EXECUTOR_QUEUE, json.dumps(command))
        item = await self.redis.brpop(result_key, timeout=timeout)
        if not item:
            raise TimeoutError("Extension executor timed out")
        return json.loads(item[1])

    async def next_executor_command(self, timeout: int = 1) -> dict | None:
        item = await self.redis.brpop(self.EXECUTOR_QUEUE, timeout=timeout)
        return json.loads(item[1]) if item else None

    async def complete_executor_command(self, command_id: str, result: dict) -> None:
        key = f"insightpilot:executor:result:{command_id}"
        await self.redis.lpush(key, json.dumps(result))
        await self.redis.expire(key, 60)

    async def ping(self) -> bool:
        return bool(await self.redis.ping())

    async def close(self) -> None:
        await self.redis.aclose()


class MemoryBroker(Broker):
    def __init__(self):
        self.jobs: asyncio.Queue[Job] = asyncio.Queue()
        self.commands: asyncio.Queue[dict] = asyncio.Queue()
        self.results: dict[str, asyncio.Future[dict]] = {}

    async def enqueue(self, job: Job) -> None:
        await self.jobs.put(job)

    async def dequeue(self, timeout: int = 1) -> Job | None:
        try:
            return await asyncio.wait_for(self.jobs.get(), timeout)
        except TimeoutError:
            return None

    async def executor_command(self, command: dict, timeout: int = 45) -> dict:
        future = asyncio.get_running_loop().create_future()
        self.results[command["id"]] = future
        await self.commands.put(command)
        try:
            return await asyncio.wait_for(future, timeout)
        finally:
            self.results.pop(command["id"], None)

    async def next_executor_command(self, timeout: int = 1) -> dict | None:
        try:
            return await asyncio.wait_for(self.commands.get(), timeout)
        except TimeoutError:
            return None

    async def complete_executor_command(self, command_id: str, result: dict) -> None:
        future = self.results.get(command_id)
        if future and not future.done():
            future.set_result(result)

    async def ping(self) -> bool:
        return True

    async def close(self) -> None:
        return None
