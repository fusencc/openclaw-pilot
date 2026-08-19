from __future__ import annotations

import base64
from abc import ABC, abstractmethod
from urllib.parse import parse_qs, unquote, urlparse

from bs4 import BeautifulSoup

from .domain import SearchEngine, SearchResult


class SearchBlockedError(RuntimeError):
    pass


class SearchAdapter(ABC):
    engine: SearchEngine

    @abstractmethod
    def parse(self, html: str) -> list[SearchResult]:
        raise NotImplementedError

    def ensure_not_blocked(self, html: str) -> None:
        markers = ("unusual traffic", "detected unusual traffic", "verify you are human", "验证码")
        lower = html.lower()
        if any(marker in lower for marker in markers):
            raise SearchBlockedError(f"{self.engine} search is blocked by a verification page")


class GoogleSearchAdapter(SearchAdapter):
    engine = SearchEngine.GOOGLE

    def parse(self, html: str) -> list[SearchResult]:
        self.ensure_not_blocked(html)
        soup = BeautifulSoup(html, "html.parser")
        results: list[SearchResult] = []
        for heading in soup.select("a:has(h3)"):
            title_node = heading.select_one("h3")
            raw_url = heading.get("href", "")
            raw_url = unwrap_google_url(raw_url)
            if title_node and raw_url.startswith("http"):
                parent = heading.find_parent(["div", "article"])
                snippet_node = parent.select_one("[data-sncf], .VwiC3b") if parent else None
                results.append(
                    SearchResult(
                        title=title_node.get_text(" ", strip=True),
                        url=unquote(raw_url),
                        snippet=snippet_node.get_text(" ", strip=True) if snippet_node else "",
                        engine=self.engine,
                    )
                )
        return deduplicate_results(results)


class BingSearchAdapter(SearchAdapter):
    engine = SearchEngine.BING

    def parse(self, html: str) -> list[SearchResult]:
        self.ensure_not_blocked(html)
        soup = BeautifulSoup(html, "html.parser")
        results: list[SearchResult] = []
        for item in soup.select("li.b_algo"):
            anchor = item.select_one("h2 a")
            if not anchor:
                continue
            target_url = unwrap_bing_url(anchor.get("href", ""))
            if not target_url.startswith("http"):
                continue
            snippet = item.select_one(".b_caption p, .b_lineclamp2")
            results.append(
                SearchResult(
                    title=anchor.get_text(" ", strip=True),
                    url=target_url,
                    snippet=snippet.get_text(" ", strip=True) if snippet else "",
                    engine=self.engine,
                )
            )
        return deduplicate_results(results)


def unwrap_bing_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    if parsed.netloc not in {"bing.com", "www.bing.com"} or parsed.path != "/ck/a":
        return raw_url
    encoded = parse_qs(parsed.query).get("u", [""])[0]
    if not encoded.startswith("a1"):
        return raw_url
    payload = encoded[2:]
    try:
        padding = "=" * (-len(payload) % 4)
        decoded = base64.urlsafe_b64decode(payload + padding).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return raw_url
    return decoded if decoded.startswith(("http://", "https://")) else raw_url


def unwrap_google_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    if parsed.path != "/url":
        return raw_url
    if parsed.netloc and parsed.netloc not in {
        "google.com",
        "www.google.com",
        "google.com.hk",
        "www.google.com.hk",
    }:
        return raw_url
    query = parse_qs(parsed.query)
    return query.get("q", query.get("url", [raw_url]))[0]


def normalize_search_result_url(engine: SearchEngine, raw_url: str) -> str:
    return unwrap_google_url(raw_url) if engine == SearchEngine.GOOGLE else unwrap_bing_url(raw_url)


def deduplicate_results(results: list[SearchResult]) -> list[SearchResult]:
    seen: set[str] = set()
    unique: list[SearchResult] = []
    for result in results:
        parsed = urlparse(result.url)
        normalized = parsed._replace(fragment="").geturl().rstrip("/")
        if normalized in seen:
            continue
        seen.add(normalized)
        unique.append(result)
    return unique


SEARCH_ADAPTERS: dict[SearchEngine, SearchAdapter] = {
    SearchEngine.GOOGLE: GoogleSearchAdapter(),
    SearchEngine.BING: BingSearchAdapter(),
}
