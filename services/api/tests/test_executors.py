from __future__ import annotations

import asyncio

import pytest

from insightpilot.broker import MemoryBroker
from insightpilot.domain import SearchEngine
from insightpilot.executors import ExtensionExecutor, PlaywrightExecutor


async def respond_to_commands(broker: MemoryBroker, responses: list[dict]) -> None:
    for response in responses:
        command = await broker.next_executor_command()
        await broker.complete_executor_command(command["id"], response)


@pytest.mark.asyncio
async def test_extension_executor_search_and_capture(monkeypatch):
    broker = MemoryBroker()

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(asyncio, "sleep", no_sleep)
    responses = [
        {"ok": True, "data": {}},
        {"ok": True, "data": [{"title": "Vendor", "url": "https://vendor.example"}]},
        {"ok": True, "data": {}},
        {
            "ok": True,
            "data": {
                "title": "Vendor",
                "url": "https://vendor.example",
                "content": "enterprise evidence",
                "rawCharCount": 19,
                "returnedCharCount": 19,
                "isTruncated": False,
            },
        },
    ]
    responder = asyncio.create_task(respond_to_commands(broker, responses))
    executor = ExtensionExecutor(broker, "task-1")
    results = await executor.search(SearchEngine.BING, "enterprise AI")
    page = await executor.capture("https://vendor.example")
    await responder
    assert results[0].title == "Vendor"
    assert page.content == "enterprise evidence"


@pytest.mark.asyncio
async def test_extension_executor_surfaces_tool_error():
    broker = MemoryBroker()
    responder = asyncio.create_task(
        respond_to_commands(broker, [{"ok": False, "error": "origin approval required"}])
    )
    executor = ExtensionExecutor(broker, "task-1")
    with pytest.raises(RuntimeError, match="approval"):
        await executor._command("navigate", {"url": "https://vendor.example"})
    await responder


class FakePage:
    url = "https://www.bing.com/search"

    async def goto(self, url, **_kwargs):
        self.url = url
        return None

    async def content(self):
        return '<li class="b_algo"><h2><a href="https://vendor.example">Vendor</a></h2></li>'

    async def evaluate(self, _script, _limit):
        return {
            "title": "Vendor",
            "url": "https://vendor.example",
            "content": "evidence",
            "rawCharCount": 8,
        }


@pytest.mark.asyncio
async def test_playwright_executor_uses_search_adapter(monkeypatch):
    executor = PlaywrightExecutor()
    page = FakePage()

    async def fake_page():
        return page

    monkeypatch.setattr(executor, "_ensure_page", fake_page)
    results = await executor.search(SearchEngine.BING, "enterprise AI")
    assert results[0].url == "https://vendor.example"


@pytest.mark.asyncio
async def test_playwright_executor_captures_and_closes_isolated_context(monkeypatch):
    executor = PlaywrightExecutor(max_page_chars=1_000)
    page = FakePage()

    async def fake_page():
        return page

    monkeypatch.setattr(executor, "_ensure_page", fake_page)
    monkeypatch.setattr(
        "insightpilot.executors.validate_public_http_url", lambda url, **_kwargs: url
    )
    captured = await executor.capture("https://vendor.example")
    assert captured.title == "Vendor"
    assert captured.returned_char_count == 8
    assert captured.is_truncated is False

    class Closable:
        def __init__(self):
            self.closed = False

        async def close(self):
            self.closed = True

        async def stop(self):
            self.closed = True

    context = Closable()
    browser = Closable()
    playwright = Closable()
    executor._context = context
    executor._browser = browser
    executor._playwright = playwright
    await executor.close()
    assert context.closed and browser.closed and playwright.closed
