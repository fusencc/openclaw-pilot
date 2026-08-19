from __future__ import annotations

import asyncio
import uuid
from abc import ABC, abstractmethod
from typing import Any
from urllib.parse import quote_plus

from .broker import Broker
from .domain import CapturedPage, SearchEngine, SearchResult
from .search import SEARCH_ADAPTERS, normalize_search_result_url
from .security import validate_public_http_url


class BrowserExecutor(ABC):
    @abstractmethod
    async def search(self, engine: SearchEngine, query: str) -> list[SearchResult]:
        raise NotImplementedError

    @abstractmethod
    async def capture(self, url: str) -> CapturedPage:
        raise NotImplementedError

    async def close(self) -> None:
        return None


class ExtensionExecutor(BrowserExecutor):
    def __init__(self, broker: Broker, task_id: str):
        self.broker = broker
        self.task_id = task_id

    async def _command(self, tool: str, arguments: dict[str, Any]) -> Any:
        command = {
            "id": str(uuid.uuid4()),
            "taskId": self.task_id,
            "tool": tool,
            "arguments": arguments,
        }
        result = await self.broker.executor_command(command)
        if not result.get("ok"):
            raise RuntimeError(result.get("error") or f"Extension tool {tool} failed")
        return result.get("data")

    async def search(self, engine: SearchEngine, query: str) -> list[SearchResult]:
        await self._command("search", {"engine": engine.value, "query": query})
        await asyncio.sleep(2)
        links = await self._command("extract_links", {})
        results = []
        for item in links or []:
            if not isinstance(item, dict):
                continue
            url = normalize_search_result_url(engine, item.get("url", ""))
            if url.startswith("http"):
                results.append(SearchResult(title=item["title"], url=url, engine=engine))
        return results[:10]

    async def capture(self, url: str) -> CapturedPage:
        validate_public_http_url(url)
        await self._command("navigate", {"url": url})
        await asyncio.sleep(2)
        data = await self._command("capture_page", {})
        return CapturedPage(
            title=data["title"],
            url=data["url"],
            content=data["content"],
            raw_char_count=data["rawCharCount"],
            returned_char_count=data["returnedCharCount"],
            is_truncated=data["isTruncated"],
        )


class PlaywrightExecutor(BrowserExecutor):
    def __init__(self, *, max_page_chars: int = 100_000):
        self.max_page_chars = max_page_chars
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    async def _ensure_page(self):
        if self._page:
            return self._page
        from playwright.async_api import async_playwright

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=True,
            chromium_sandbox=True,
        )
        self._context = await self._browser.new_context(accept_downloads=False)
        self._page = await self._context.new_page()
        return self._page

    async def search(self, engine: SearchEngine, query: str) -> list[SearchResult]:
        page = await self._ensure_page()
        url = (
            f"https://www.google.com/search?q={quote_plus(query)}"
            if engine == SearchEngine.GOOGLE
            else f"https://www.bing.com/search?q={quote_plus(query)}"
        )
        await page.goto(url, wait_until="domcontentloaded", timeout=20_000)
        return SEARCH_ADAPTERS[engine].parse(await page.content())

    async def capture(self, url: str) -> CapturedPage:
        validate_public_http_url(url, resolve_dns=True)
        page = await self._ensure_page()
        response = await page.goto(url, wait_until="domcontentloaded", timeout=25_000)
        if response and response.url != url:
            validate_public_http_url(response.url, resolve_dns=True)
        data = await page.evaluate(
            """(limit) => {
              const root = document.querySelector('article,main,[role="main"]') || document.body;
              const clone = root.cloneNode(true);
              const noise = 'script,style,noscript,nav,footer,aside,form,button';
              clone.querySelectorAll(noise).forEach(n => n.remove());
              const raw = (clone.innerText || clone.textContent || '').replace(/\\s+/g, ' ').trim();
              return {
                title: document.title,
                url: location.href,
                content: raw.slice(0, limit),
                rawCharCount: raw.length
              };
            }""",
            self.max_page_chars,
        )
        return CapturedPage(
            title=data["title"],
            url=data["url"],
            content=data["content"],
            raw_char_count=data["rawCharCount"],
            returned_char_count=len(data["content"]),
            is_truncated=data["rawCharCount"] > len(data["content"]),
        )

    async def close(self) -> None:
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
