import httpx
import pytest

from insightpilot.config import Settings
from insightpilot.providers import OpenAICompatibleProvider, ProviderError, build_providers


def provider_with_transport(handler) -> OpenAICompatibleProvider:
    settings = Settings(
        provider="openai",
        chat_api_key="test-key",
        chat_base_url="https://models.example/v1",
    )
    provider = OpenAICompatibleProvider(settings)
    provider.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return provider


@pytest.mark.asyncio
async def test_openai_compatible_chat_and_embeddings():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/chat/completions"):
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": "Evidence answer"}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 3},
                },
            )
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1, 0.2]}]})

    provider = provider_with_transport(handler)
    chat = await provider.complete(system="rules", user="evidence")
    vectors = await provider.embed(["evidence"])
    assert chat.text == "Evidence answer"
    assert chat.input_tokens == 10
    assert vectors == [[0.1, 0.2]]


@pytest.mark.asyncio
async def test_provider_rejects_missing_key_and_malformed_response():
    missing = OpenAICompatibleProvider(Settings(provider="openai", chat_api_key=""))
    with pytest.raises(ProviderError, match="not configured"):
        await missing.complete(system="rules", user="evidence")

    malformed = provider_with_transport(lambda _request: httpx.Response(200, json={"choices": []}))
    with pytest.raises(ProviderError, match="invalid chat"):
        await malformed.complete(system="rules", user="evidence")


@pytest.mark.asyncio
async def test_provider_normalizes_http_errors():
    provider = provider_with_transport(lambda _request: httpx.Response(429, text="rate limited"))
    with pytest.raises(ProviderError, match="HTTP 429"):
        await provider.complete(system="rules", user="evidence")


def test_provider_factory_keeps_openclaw_optional():
    chat, embedding = build_providers(Settings(provider="openclaw"))
    assert chat is embedding
    assert isinstance(chat, OpenAICompatibleProvider)
