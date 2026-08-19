from __future__ import annotations

import hashlib
import json
import math
from abc import ABC, abstractmethod

import httpx

from .config import Settings
from .domain import ProviderResponse


class ProviderError(RuntimeError):
    pass


class ChatProvider(ABC):
    @abstractmethod
    async def complete(self, *, system: str, user: str) -> ProviderResponse:
        raise NotImplementedError


class EmbeddingProvider(ABC):
    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class MockProvider(ChatProvider, EmbeddingProvider):
    """Deterministic provider for tests and the no-cost demo mode."""

    def __init__(self, dimensions: int = 1536):
        self.dimensions = dimensions

    async def complete(self, *, system: str, user: str) -> ProviderResponse:
        digest = hashlib.sha256(user.encode()).hexdigest()[:12]
        if "JSON" in system.upper():
            text = json.dumps({"summary": f"Mock analysis {digest}", "findings": []})
        else:
            text = f"Mock analysis {digest}: response generated from supplied evidence."
        return ProviderResponse(
            text=text, input_tokens=len(user) // 4, output_tokens=len(text) // 4
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        words = text.lower().split()
        for word in words or [text]:
            digest = hashlib.sha256(word.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            vector[index] += -1.0 if digest[4] & 1 else 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class OpenAICompatibleProvider(ChatProvider, EmbeddingProvider):
    def __init__(self, settings: Settings):
        self.base_url = settings.chat_base_url.rstrip("/")
        self.api_key = settings.chat_api_key
        self.chat_model = settings.chat_model
        self.embedding_model = settings.embedding_model
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=5.0))

    async def complete(self, *, system: str, user: str) -> ProviderResponse:
        payload = {
            "model": self.chat_model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.1,
        }
        data = await self._post("/chat/completions", payload)
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise ProviderError("Provider returned an invalid chat response") from error
        if not isinstance(text, str) or not text.strip():
            raise ProviderError("Provider returned an empty chat response")
        usage = data.get("usage") or {}
        return ProviderResponse(
            text=text,
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        data = await self._post("/embeddings", {"model": self.embedding_model, "input": texts})
        try:
            ordered = sorted(data["data"], key=lambda item: item["index"])
            vectors = [item["embedding"] for item in ordered]
        except (KeyError, TypeError) as error:
            raise ProviderError("Provider returned an invalid embedding response") from error
        if len(vectors) != len(texts) or any(not vector for vector in vectors):
            raise ProviderError("Provider returned incomplete embeddings")
        return vectors

    async def _post(self, path: str, payload: dict) -> dict:
        if not self.api_key:
            raise ProviderError("Model API key is not configured")
        try:
            response = await self.client.post(
                f"{self.base_url}{path}",
                json=payload,
                headers={"authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()
            return response.json()
        except httpx.TimeoutException as error:
            raise ProviderError("Model provider timed out") from error
        except httpx.HTTPStatusError as error:
            raise ProviderError(
                f"Model provider failed with HTTP {error.response.status_code}"
            ) from error
        except (httpx.HTTPError, ValueError) as error:
            raise ProviderError("Model provider request failed") from error


class OpenClawProvider(OpenAICompatibleProvider):
    def __init__(self, settings: Settings):
        adapted = settings.model_copy(
            update={
                "chat_base_url": settings.openclaw_base_url,
                "chat_api_key": settings.openclaw_token,
            }
        )
        super().__init__(adapted)


def build_providers(settings: Settings) -> tuple[ChatProvider, EmbeddingProvider]:
    if settings.provider == "openai":
        provider = OpenAICompatibleProvider(settings)
    elif settings.provider == "openclaw":
        provider = OpenClawProvider(settings)
    else:
        provider = MockProvider(settings.embedding_dimensions)
    return provider, provider
