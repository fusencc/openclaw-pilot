import math

import pytest

from insightpilot.providers import MockProvider
from insightpilot.text import chunk_text, representative_facts


def test_chunk_text_uses_overlap_without_losing_tail():
    text = "A" * 10_000
    chunks = chunk_text(text, chunk_tokens=1_000, overlap_tokens=100)
    assert len(chunks) == 3
    assert chunks[-1].endswith("A")


def test_chunk_text_rejects_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_text("evidence", chunk_tokens=100, overlap_tokens=100)


def test_extracts_representative_facts():
    text = (
        "This is a sufficiently long evidence sentence for extraction. "
        "Another detailed fact follows here."
    )
    assert len(representative_facts(text)) == 2


@pytest.mark.asyncio
async def test_mock_embeddings_are_deterministic_and_normalized():
    provider = MockProvider(64)
    first, second = await provider.embed(["enterprise AI", "enterprise AI"])
    assert first == second
    assert math.isclose(math.sqrt(sum(value * value for value in first)), 1.0)


@pytest.mark.asyncio
async def test_mock_chat_response_is_stable():
    provider = MockProvider(64)
    first = await provider.complete(system="assistant", user="same evidence")
    second = await provider.complete(system="assistant", user="same evidence")
    assert first.text == second.text
