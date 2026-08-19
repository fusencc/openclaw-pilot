from __future__ import annotations

import hashlib
import math

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .domain import ApprovalStatus, CapturedPage, TaskStatus, ensure_transition
from .models import (
    Approval,
    Conversation,
    Fact,
    Report,
    ResearchTask,
    Source,
    SourceChunk,
    TaskEvent,
    TaskStep,
)


class Repository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_task(
        self,
        *,
        objective: str,
        search_engines: list[str],
        max_pages: int,
        executor: str,
        seed_urls: list[str],
    ) -> ResearchTask:
        task = ResearchTask(
            objective=objective,
            search_engines=search_engines,
            max_pages=max_pages,
            executor=executor,
            metrics={"seed_urls": seed_urls, "tool_calls": 0, "captured_pages": 0},
        )
        self.session.add(task)
        await self.session.flush()
        await self.add_event(task.id, "task.created", {"status": task.status})
        await self.session.commit()
        return await self.get_task(task.id)

    async def get_task(self, task_id: str) -> ResearchTask:
        statement = (
            select(ResearchTask)
            .where(ResearchTask.id == task_id)
            .execution_options(populate_existing=True)
            .options(
                selectinload(ResearchTask.approvals),
                selectinload(ResearchTask.steps),
                selectinload(ResearchTask.sources).selectinload(Source.chunks),
                selectinload(ResearchTask.report),
            )
        )
        task = await self.session.scalar(statement)
        if not task:
            raise LookupError(f"Task {task_id} was not found")
        return task

    async def increment_metrics(self, task_id: str, **increments: int | float) -> None:
        task = await self.session.get(ResearchTask, task_id)
        if not task:
            raise LookupError(f"Task {task_id} was not found")
        metrics = dict(task.metrics or {})
        for key, value in increments.items():
            metrics[key] = metrics.get(key, 0) + value
        task.metrics = metrics
        await self.session.commit()

    async def transition(
        self, task: ResearchTask, target: TaskStatus, *, error: str | None = None
    ) -> None:
        current = TaskStatus(task.status)
        if current != target:
            ensure_transition(current, target)
        task.status = target.value
        task.error = error
        await self.add_event(
            task.id,
            "task.status_changed",
            {"from": current.value, "to": target.value, "error": error},
        )
        await self.session.commit()

    async def add_event(self, task_id: str, event_type: str, payload: dict) -> TaskEvent:
        event = TaskEvent(task_id=task_id, event_type=event_type, payload=payload)
        self.session.add(event)
        await self.session.flush()
        return event

    async def events_after(self, task_id: str, event_id: int) -> list[TaskEvent]:
        statement = (
            select(TaskEvent)
            .where(TaskEvent.task_id == task_id, TaskEvent.id > event_id)
            .order_by(TaskEvent.id)
        )
        return list((await self.session.scalars(statement)).all())

    async def add_step(self, task_id: str, tool: str, input_data: dict) -> TaskStep:
        step = TaskStep(task_id=task_id, tool=tool, input=input_data, status="running")
        self.session.add(step)
        await self.session.flush()
        await self.add_event(task_id, "tool.started", {"step_id": step.id, "tool": tool})
        await self.session.commit()
        return step

    async def complete_step(self, step: TaskStep, output: dict, error: str | None = None) -> None:
        step.status = "failed" if error else "completed"
        step.output = output
        step.error = error
        await self.add_event(
            step.task_id,
            "tool.failed" if error else "tool.completed",
            {"step_id": step.id, "tool": step.tool, "error": error},
        )
        await self.session.commit()

    async def add_approvals(self, task_id: str, candidates: list[dict]) -> list[Approval]:
        approvals = [Approval(task_id=task_id, **candidate) for candidate in candidates]
        self.session.add_all(approvals)
        await self.session.flush()
        await self.add_event(task_id, "approval.requested", {"count": len(approvals)})
        await self.session.commit()
        return approvals

    async def decide_approval(self, approval_id: str, approved: bool) -> Approval:
        approval = await self.session.get(Approval, approval_id)
        if not approval:
            raise LookupError(f"Approval {approval_id} was not found")
        if approval.status != ApprovalStatus.PENDING:
            return approval
        approval.status = ApprovalStatus.APPROVED if approved else ApprovalStatus.REJECTED
        await self.add_event(
            approval.task_id,
            "approval.decided",
            {"approval_id": approval.id, "domain": approval.domain, "approved": approved},
        )
        await self.session.commit()
        return approval

    async def add_source(
        self,
        task_id: str,
        page: CapturedPage,
        domain: str,
        chunks: list[str],
        embeddings: list[list[float]],
    ) -> Source:
        async with self.session.begin_nested():
            source = Source(
                task_id=task_id,
                title=page.title,
                url=page.url,
                domain=domain,
                content=page.content,
                content_sha256=hashlib.sha256(page.content.encode()).hexdigest(),
                raw_char_count=page.raw_char_count,
                returned_char_count=page.returned_char_count,
                is_truncated=page.is_truncated,
            )
            self.session.add(source)
            await self.session.flush()
            self.session.add_all(
                [
                    SourceChunk(
                        task_id=task_id,
                        source_id=source.id,
                        position=position,
                        content=content,
                        embedding=embedding,
                    )
                    for position, (content, embedding) in enumerate(
                        zip(chunks, embeddings, strict=True)
                    )
                ]
            )
        await self.add_event(
            task_id, "source.captured", {"source_id": source.id, "url": source.url}
        )
        await self.session.commit()
        return source

    async def add_facts(self, task_id: str, source_id: str, facts: list[tuple[str, str]]) -> None:
        self.session.add_all(
            [
                Fact(task_id=task_id, source_id=source_id, claim=claim, quote=quote)
                for claim, quote in facts
            ]
        )
        await self.session.commit()

    async def facts_for_task(self, task_id: str) -> list[Fact]:
        return list((await self.session.scalars(select(Fact).where(Fact.task_id == task_id))).all())

    async def save_report(self, task_id: str, structured: dict, markdown: str) -> Report:
        report = Report(task_id=task_id, structured=structured, markdown=markdown)
        self.session.add(report)
        await self.add_event(
            task_id,
            "report.created",
            {"citation_count": len(structured.get("citations", []))},
        )
        await self.session.commit()
        return report

    async def vector_search(
        self, task_id: str, embedding: list[float], limit: int = 8
    ) -> list[SourceChunk]:
        if self.session.bind and self.session.bind.dialect.name == "postgresql":
            statement = (
                select(SourceChunk)
                .where(SourceChunk.task_id == task_id)
                .order_by(SourceChunk.embedding.cosine_distance(embedding))
                .limit(limit)
                .options(selectinload(SourceChunk.source))
            )
            return list((await self.session.scalars(statement)).all())
        statement = (
            select(SourceChunk)
            .where(SourceChunk.task_id == task_id)
            .options(selectinload(SourceChunk.source))
        )
        chunks = list((await self.session.scalars(statement)).all())
        chunks.sort(key=lambda item: _cosine_distance(item.embedding, embedding))
        return chunks[:limit]

    async def add_conversation(
        self, task_id: str, role: str, content: str, citations: list[dict]
    ) -> None:
        self.session.add(
            Conversation(task_id=task_id, role=role, content=content, citations=citations)
        )
        await self.session.commit()


def _cosine_distance(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 1.0
    return 1.0 - dot / (left_norm * right_norm)
