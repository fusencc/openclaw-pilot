# InsightPilot API

FastAPI 业务核心，负责受控调研任务、审批、状态机、证据存储、报告和 RAG 问答。

## 为什么存在

浏览器扩展不适合持有模型密钥、长期任务和企业数据。该模块把 Agent 决策、审计事件、Provider 适配和知识处理放到可测试的服务端边界。

## 核心职责

- 状态机：`created → planning → awaiting_approval → running → synthesizing → completed`。
- 异常终态：`partial`、`failed`、`cancelled`。
- OpenAI-compatible、OpenClaw 和 Mock Chat/Embedding Provider。
- PostgreSQL/pgvector 检索；SQLite 仅用于测试。
- REST、SSE、WebSocket、健康检查和 Prometheus 指标。
- SSRF、Prompt 注入隔离、5 页面上限和证据引用。

## 快速使用

```bash
uv sync --all-extras
INSIGHTPILOT_REDIS_URL=memory:// uv run uvicorn insightpilot.main:app --reload
```

打开 `http://127.0.0.1:8000/docs`。Mock Provider 不需要密钥。

## 依赖关系

依赖 PostgreSQL、pgvector、Redis 和可选模型服务；由扩展和 Worker 调用。

## 测试

```bash
uv run ruff check services/api/src services/api/tests
uv run pytest services/api/tests --cov=insightpilot --cov-report=term-missing
```

详见 [DESIGN.md](DESIGN.md) 和 [OpenAPI](../../docs/openapi.json)。
