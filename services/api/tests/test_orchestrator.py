from __future__ import annotations

import pytest

from insightpilot.domain import CapturedPage, SearchEngine, SearchResult, TaskStatus
from insightpilot.executors import BrowserExecutor
from insightpilot.orchestrator import ResearchOrchestrator
from insightpilot.repository import Repository


class FakeExecutor(BrowserExecutor):
    def __init__(self, *, fail_url: str | None = None, redirect_url: str | None = None):
        self.fail_url = fail_url
        self.redirect_url = redirect_url

    async def search(self, engine: SearchEngine, query: str) -> list[SearchResult]:
        offset = 0 if engine == SearchEngine.GOOGLE else 3
        return [
            SearchResult(
                title=f"Vendor {index}",
                url=f"https://vendor{index}.example/product",
                snippet=f"Evidence for {query}",
                engine=engine,
            )
            for index in range(offset, offset + 3)
        ]

    async def capture(self, url: str) -> CapturedPage:
        if url == self.fail_url:
            raise RuntimeError("capture blocked")
        content = (
            f"The product at {url} provides enterprise research capabilities "
            "and audit evidence. "
            "Pricing and target users are documented on this source page. "
        ) * 20
        return CapturedPage(
            title=f"Source {url}",
            url=self.redirect_url or url,
            content=content,
            raw_char_count=len(content),
            returned_char_count=len(content),
            is_truncated=False,
        )


@pytest.mark.asyncio
async def test_mock_five_page_research_report_and_rag(database, broker, provider, settings):
    async with database.sessions() as session:
        repository = Repository(session)
        task = await repository.create_task(
            objective="Compare enterprise knowledge products",
            search_engines=["google", "bing"],
            max_pages=5,
            executor="playwright",
            seed_urls=[],
        )
        orchestrator = ResearchOrchestrator(
            repository=repository,
            broker=broker,
            settings=settings,
            chat_provider=provider,
            embedding_provider=provider,
            executor=FakeExecutor(),
        )
        await orchestrator.plan(task.id)
        task = await repository.get_task(task.id)
        assert task.status == TaskStatus.AWAITING_APPROVAL
        assert len(task.approvals) == 6
        for approval in task.approvals:
            await repository.decide_approval(approval.id, True)
        await orchestrator.run(task.id)
        task = await repository.get_task(task.id)
        assert task.status == TaskStatus.COMPLETED
        assert len(task.sources) == 5
        assert task.report and len(task.report.structured["citations"]) >= 5
        assert "## 对比矩阵" in task.report.markdown
        assert task.metrics["captured_pages"] == 5
        assert task.metrics["tool_successes"] == 7
        assert task.metrics["model_calls"] == 1

        answer, citations = await orchestrator.answer(
            task.id, "Which products have audit evidence?"
        )
        assert citations
        assert citations[0]["source_id"] in answer
        task = await repository.get_task(task.id)
        assert task.metrics["model_calls"] == 2


@pytest.mark.asyncio
async def test_partial_result_keeps_successful_sources(database, broker, provider, settings):
    failing_url = "https://vendor0.example/product"
    async with database.sessions() as session:
        repository = Repository(session)
        task = await repository.create_task(
            objective="Compare products",
            search_engines=["google"],
            max_pages=2,
            executor="playwright",
            seed_urls=[],
        )
        orchestrator = ResearchOrchestrator(
            repository=repository,
            broker=broker,
            settings=settings,
            chat_provider=provider,
            embedding_provider=provider,
            executor=FakeExecutor(fail_url=failing_url),
        )
        await orchestrator.plan(task.id)
        task = await repository.get_task(task.id)
        for approval in task.approvals:
            await repository.decide_approval(approval.id, True)
        await orchestrator.run(task.id)
        task = await repository.get_task(task.id)
        assert task.status == TaskStatus.PARTIAL
        assert len(task.sources) == 1


@pytest.mark.asyncio
async def test_unapproved_cross_domain_redirect_is_rejected(database, broker, provider, settings):
    async with database.sessions() as session:
        repository = Repository(session)
        task = await repository.create_task(
            objective="Compare products",
            search_engines=["google"],
            max_pages=1,
            executor="playwright",
            seed_urls=[],
        )
        orchestrator = ResearchOrchestrator(
            repository=repository,
            broker=broker,
            settings=settings,
            chat_provider=provider,
            embedding_provider=provider,
            executor=FakeExecutor(redirect_url="https://unapproved.example/landing"),
        )
        await orchestrator.plan(task.id)
        task = await repository.get_task(task.id)
        await repository.decide_approval(task.approvals[0].id, True)
        await orchestrator.run(task.id)
        task = await repository.get_task(task.id)
        assert task.status == TaskStatus.FAILED
        assert "unapproved domain" in task.error
