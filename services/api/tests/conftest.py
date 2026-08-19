from __future__ import annotations

import pytest
import pytest_asyncio

from insightpilot.broker import MemoryBroker
from insightpilot.config import Settings
from insightpilot.database import Database
from insightpilot.providers import MockProvider


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        environment="test",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        redis_url="memory://",
        provider="mock",
        inline_worker=True,
    )


@pytest_asyncio.fixture
async def database(settings):
    value = Database(settings)
    await value.create_schema()
    yield value
    await value.dispose()


@pytest.fixture
def broker() -> MemoryBroker:
    return MemoryBroker()


@pytest.fixture
def provider(settings) -> MockProvider:
    return MockProvider(settings.embedding_dimensions)
