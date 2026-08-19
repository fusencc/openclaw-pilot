# InsightPilot Worker

独立异步任务进程，从 Redis 消费调研任务并调用共享 Agent 编排逻辑与 Playwright 执行器。

## 为什么存在

搜索、浏览、向量化和报告生成是长任务，不应占用 API 请求进程。Worker 提供独立失败域和未来水平扩展边界。

## 核心职责

- 消费 `plan`、`run` 两类幂等任务消息。
- 创建隔离 Playwright BrowserContext。
- 执行编排并把状态、步骤和事件持久化。
- 处理 SIGINT/SIGTERM，关闭 Broker 和数据库连接。

不提供公共 HTTP API，也不保存浏览器登录态。

## 快速使用

```bash
INSIGHTPILOT_DATABASE_URL=postgresql+asyncpg://... \
INSIGHTPILOT_REDIS_URL=redis://127.0.0.1:6379/0 \
uv run python -m insightpilot_worker.main
```

依赖 `insightpilot-api` 工作区包、Redis、PostgreSQL 和 Playwright Chromium。

详见 [DESIGN.md](DESIGN.md)。
