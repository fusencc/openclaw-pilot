from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field

import structlog
from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from .broker import Broker, Job, MemoryBroker, RedisBroker
from .config import Settings, get_settings
from .database import Database
from .domain import TERMINAL_STATUSES, ApprovalStatus, TaskStatus
from .orchestrator import ResearchOrchestrator
from .providers import ChatProvider, EmbeddingProvider, build_providers
from .repository import Repository
from .runtime import process_job
from .schemas import (
    ApprovalDecision,
    DemoSessionCreate,
    DemoSessionView,
    QuestionAnswer,
    QuestionCreate,
    ReportView,
    TaskCreate,
    TaskView,
)

logger = structlog.get_logger()
REQUESTS = Counter(
    "insightpilot_http_requests_total", "HTTP requests", ["method", "path", "status"]
)
LATENCY = Histogram("insightpilot_http_request_seconds", "HTTP request latency", ["method", "path"])


@dataclass
class AppContext:
    settings: Settings
    database: Database
    broker: Broker
    chat_provider: ChatProvider
    embedding_provider: EmbeddingProvider
    inline_jobs: set[asyncio.Task] = field(default_factory=set)
    demo_sessions: dict[str, float] = field(default_factory=dict)

    def submit(self, job: Job) -> None:
        task = asyncio.create_task(
            process_job(
                job,
                database=self.database,
                broker=self.broker,
                settings=self.settings,
                chat_provider=self.chat_provider,
                embedding_provider=self.embedding_provider,
            )
        )
        self.inline_jobs.add(task)
        task.add_done_callback(self.inline_jobs.discard)


def build_context(settings: Settings) -> AppContext:
    database = Database(settings)
    broker: Broker = (
        MemoryBroker() if settings.redis_url == "memory://" else RedisBroker(settings.redis_url)
    )
    chat, embeddings = build_providers(settings)
    return AppContext(settings, database, broker, chat, embeddings)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    context = build_context(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await context.database.create_schema()
        cleanup_task = asyncio.create_task(cleanup_demo_sessions(context))
        yield
        cleanup_task.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup_task
        for task in context.inline_jobs:
            task.cancel()
        await context.broker.close()
        await context.database.dispose()

    app = FastAPI(
        title="InsightPilot API",
        version="2.0.0",
        description=(
            "Controlled browser research agent with approvals and evidence-grounded outputs."
        ),
        lifespan=lifespan,
    )
    app.state.context = context
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["content-type", "last-event-id"],
    )

    @app.middleware("http")
    async def observe_requests(request: Request, call_next):
        started = time.monotonic()
        response = await call_next(request)
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        REQUESTS.labels(request.method, path, response.status_code).inc()
        LATENCY.labels(request.method, path).observe(time.monotonic() - started)
        return response

    async def repository(request: Request) -> AsyncIterator[Repository]:
        async with request.app.state.context.database.sessions() as session:
            yield Repository(session)

    def app_context(request: Request) -> AppContext:
        return request.app.state.context

    @app.get("/healthz")
    async def health() -> dict:
        return {"status": "ok"}

    @app.get("/readyz")
    async def ready(ctx: AppContext = Depends(app_context)) -> dict:
        try:
            async with ctx.database.engine.connect() as connection:
                await connection.exec_driver_sql("SELECT 1")
            broker_ready = await ctx.broker.ping()
        except Exception as error:
            raise HTTPException(status_code=503, detail="Dependencies are not ready") from error
        return {"status": "ready", "database": True, "broker": broker_ready}

    @app.get("/metrics")
    async def metrics() -> PlainTextResponse:
        return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.post("/api/v1/tasks", response_model=TaskView, status_code=status.HTTP_201_CREATED)
    async def create_task(
        payload: TaskCreate,
        repo: Repository = Depends(repository),
        ctx: AppContext = Depends(app_context),
    ):
        task = await repo.create_task(
            objective=payload.objective,
            search_engines=list(payload.search_engines),
            max_pages=min(payload.max_pages, ctx.settings.max_pages),
            executor=payload.executor,
            seed_urls=[str(item) for item in payload.seed_urls],
        )
        await dispatch_job(ctx, Job(kind="plan", task_id=task.id))
        return task

    @app.get("/api/v1/tasks/{task_id}", response_model=TaskView)
    async def get_task(task_id: str, repo: Repository = Depends(repository)):
        return await task_or_404(repo, task_id)

    @app.get("/api/v1/tasks/{task_id}/events")
    async def task_events(
        task_id: str,
        request: Request,
        ctx: AppContext = Depends(app_context),
    ) -> StreamingResponse:
        async with ctx.database.sessions() as session:
            await task_or_404(Repository(session), task_id)
        last_id = int(request.headers.get("last-event-id", "0") or 0)

        async def stream():
            cursor = last_id
            while not await request.is_disconnected():
                async with ctx.database.sessions() as session:
                    repo = Repository(session)
                    events = await repo.events_after(task_id, cursor)
                    task = await repo.get_task(task_id)
                for event in events:
                    cursor = event.id
                    payload = json.dumps(event.payload, ensure_ascii=False)
                    yield f"id: {event.id}\nevent: {event.event_type}\ndata: {payload}\n\n"
                if TaskStatus(task.status) in TERMINAL_STATUSES and not events:
                    break
                if not events:
                    yield ": keepalive\n\n"
                await asyncio.sleep(1)

        return StreamingResponse(stream(), media_type="text/event-stream")

    @app.post("/api/v1/tasks/{task_id}/approvals/{approval_id}", response_model=TaskView)
    async def decide_approval(
        task_id: str,
        approval_id: str,
        payload: ApprovalDecision,
        repo: Repository = Depends(repository),
        ctx: AppContext = Depends(app_context),
    ):
        task = await task_or_404(repo, task_id)
        if TaskStatus(task.status) != TaskStatus.AWAITING_APPROVAL:
            raise HTTPException(status_code=409, detail="Task is not awaiting approval")
        try:
            approval = await repo.decide_approval(approval_id, payload.approved)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        if approval.task_id != task_id:
            raise HTTPException(status_code=404, detail="Approval does not belong to task")
        task = await repo.get_task(task_id)
        if all(item.status != ApprovalStatus.PENDING for item in task.approvals):
            await dispatch_job(ctx, Job(kind="run", task_id=task_id))
        return task

    @app.post("/api/v1/tasks/{task_id}/cancel", response_model=TaskView)
    async def cancel_task(task_id: str, repo: Repository = Depends(repository)):
        task = await task_or_404(repo, task_id)
        current = TaskStatus(task.status)
        if current not in TERMINAL_STATUSES:
            await repo.transition(task, TaskStatus.CANCELLED)
        return await repo.get_task(task_id)

    @app.get("/api/v1/tasks/{task_id}/report", response_model=ReportView)
    async def get_report(task_id: str, repo: Repository = Depends(repository)):
        task = await task_or_404(repo, task_id)
        if not task.report:
            raise HTTPException(status_code=409, detail="Report is not ready")
        return ReportView(structured=task.report.structured, markdown=task.report.markdown)

    @app.post("/api/v1/tasks/{task_id}/questions", response_model=QuestionAnswer)
    async def ask_question(
        task_id: str,
        payload: QuestionCreate,
        repo: Repository = Depends(repository),
        ctx: AppContext = Depends(app_context),
    ):
        task = await task_or_404(repo, task_id)
        if TaskStatus(task.status) not in {TaskStatus.COMPLETED, TaskStatus.PARTIAL}:
            raise HTTPException(status_code=409, detail="Task has no completed evidence set")
        orchestrator = ResearchOrchestrator(
            repository=repo,
            broker=ctx.broker,
            settings=ctx.settings,
            chat_provider=ctx.chat_provider,
            embedding_provider=ctx.embedding_provider,
        )
        answer, citations = await orchestrator.answer(task_id, payload.question)
        return QuestionAnswer(answer=answer, citations=citations)

    @app.websocket("/api/v1/executors/extension")
    async def extension_executor(websocket: WebSocket):
        await websocket.accept()
        try:
            while True:
                command = await context.broker.next_executor_command(timeout=1)
                if command:
                    await websocket.send_json(command)
                try:
                    message = await asyncio.wait_for(websocket.receive_json(), timeout=0.1)
                except TimeoutError:
                    continue
                if message.get("type") == "result" and message.get("id"):
                    await context.broker.complete_executor_command(message["id"], message)
        except WebSocketDisconnect:
            logger.info("extension_executor_disconnected")

    @app.post("/api/v1/demo/sessions", response_model=DemoSessionView, status_code=201)
    async def create_demo_session(
        payload: DemoSessionCreate,
        ctx: AppContext = Depends(app_context),
    ):
        session_id = str(uuid.uuid4())
        ctx.demo_sessions[session_id] = time.monotonic() + 1_800
        logger.info("demo_session_created", session_id=session_id, topic_length=len(payload.topic))
        return DemoSessionView(id=session_id)

    return app


async def task_or_404(repository: Repository, task_id: str):
    try:
        return await repository.get_task(task_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


async def dispatch_job(context: AppContext, job: Job) -> None:
    if context.settings.inline_worker:
        context.submit(job)
    else:
        await context.broker.enqueue(job)


async def cleanup_demo_sessions(context: AppContext) -> None:
    while True:
        now = time.monotonic()
        expired = [key for key, expires_at in context.demo_sessions.items() if expires_at <= now]
        for key in expired:
            context.demo_sessions.pop(key, None)
        await asyncio.sleep(60)


app = create_app()
