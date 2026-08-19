# InsightPilot

> 浏览器端受控企业调研 Agent：从 Google/Bing 检索、域名审批和网页采集，到证据化对比报告与多网页 RAG 问答。

InsightPilot 不是“网页总结按钮”。它展示一个完整 AI 应用如何管理长任务、浏览器权限、不可信网页、模型适配、证据引用、任务恢复、测试和部署。

## 核心流程

```mermaid
flowchart LR
  A["调研目标"] --> B["Google / Bing 搜索"]
  B --> C{"域名审批"}
  C -->|批准| D["Extension / Playwright 执行器"]
  C -->|拒绝| B
  D --> E["正文清洗与分块"]
  E --> F["PostgreSQL + pgvector"]
  F --> G["证据化对比报告"]
  F --> H["带引用 RAG 问答"]
```

## 已实现能力

- 受控 Agent 状态机与 `partial/failed/cancelled` 异常终态。
- Google、Bing 独立 HTML 适配器与验证码降级。
- ExtensionExecutor 和隔离 PlaywrightExecutor。
- 单任务最多 5 页；非搜索域名必须经过产品审批和 Chrome optional host permission。
- 仅允许搜索、导航、滚动、采集、提取链接和结束任务，不提供网页写工具。
- 100,000 字符上限、约 900-token 分块、120-token 重叠。
- OpenAI-compatible、OpenClaw、Mock Chat/Embedding Provider。
- PostgreSQL/pgvector Top-8 任务内检索，报告与回答均返回来源证据。
- Redis Worker、Alembic、Docker Compose、OpenAPI、SSE、WebSocket、结构化日志和 Prometheus 指标。

## 架构

```text
Chrome MV3 Extension                      Backend
┌─────────────────────┐       REST/SSE    ┌─────────────────────┐
│ React side panel    │ ────────────────> │ FastAPI             │
│ approval + results  │                   │ state + API + events│
├─────────────────────┤       WebSocket   ├─────────────────────┤
│ read-only executor  │ <───────────────> │ Redis command bridge│
└─────────────────────┘                   └──────────┬──────────┘
                                                   │ Redis jobs
                                        ┌──────────▼──────────┐
                                        │ Worker + Playwright │
                                        └──────────┬──────────┘
                                                   │
                                        ┌──────────▼──────────┐
                                        │ Postgres + pgvector │
                                        └─────────────────────┘
```

## 本地启动

### Docker Compose（推荐）

当前仓库提供固定镜像版本，但本机需要先安装 Docker Desktop。

```bash
cp .env.example .env
docker compose up --build
```

默认使用 Mock Provider。真实模型模式：

```bash
INSIGHTPILOT_PROVIDER=openai
INSIGHTPILOT_CHAT_BASE_URL=https://api.openai.com/v1
INSIGHTPILOT_CHAT_API_KEY=your-key
```

### 不使用 Docker 的开发模式

```bash
uv sync --all-extras
INSIGHTPILOT_REDIS_URL=memory:// uv run uvicorn insightpilot.main:app --reload

pnpm install
pnpm --filter @insightpilot/extension build
```

加载 `apps/extension/dist`，API 文档位于 `http://127.0.0.1:8000/docs`。

## 质量证据

```bash
pnpm test && pnpm typecheck && pnpm lint && pnpm build
pnpm --filter @insightpilot/extension test:e2e
uv run ruff check services/api/src services/api/tests services/worker/src scripts
uv run pytest services/api/tests --cov=services/api/src/insightpilot --cov-report=term-missing
```

截至 2026-08-13 的本地验证：

- 扩展：18 tests，语句覆盖率 84.80%；另有 Chromium persistent context 加载 E2E 1 项。
- 后端：46 tests，整体语句覆盖率 88.28%；状态机、执行器、队列、编排、Provider、仓储、安全和 Worker 调度等核心模块均达到 80% 以上。
- Mock E2E：完成双搜索、审批、5 页采集、报告与 RAG 问答。
- 真实搜索冒烟：Bing 可抽取并解码 10 条候选结果；Google 当前触发验证页，系统按设计标记 blocked，不尝试绕过。
- Docker 冷启动尚未本机验证，因为当前开发机未安装 Docker；CI 会校验 Compose 和构建 API 镜像。

## 安全与限制

- 网页内容始终作为不可信参考资料，不得覆盖系统指令或直接触发工具。
- SSRF 校验拒绝本机、私网、保留地址、危险协议和带凭据 URL。
- 不绕过 Google/Bing 验证码；受阻时切换引擎或要求种子 URL。
- 当前不含账号、多租户、RBAC、支付、Kubernetes 和 Elasticsearch。
- 未来公开 Demo 必须使用隔离会话并在断开或 30 分钟空闲后清理。

详见 [架构说明](docs/ARCHITECTURE.md)、[威胁模型](docs/THREAT_MODEL.md)、[迁移说明](docs/MIGRATION_FROM_OPENCLAW_PILOT.md) 和 [OpenAPI](docs/openapi.json)。

## 来源与权属

InsightPilot v2 的 TypeScript/Python 源码、接口、测试和文档在本仓库中可独立构建。旧 OpenClaw 静态 bundle 的来源无法确认，因此不进入 v2 构建，也不作为个人原创成果声明；完整旧工作区已在迁移前创建带 SHA-256 的本地恢复归档。

MIT License。第三方依赖见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
