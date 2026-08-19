# InsightPilot Worker 设计

## 设计目标

把长时间 Agent 工作从 API 进程分离，并让本地 Compose 与未来云端部署使用同一执行代码。

## 方案选择

```text
FastAPI ──LPUSH──> Redis jobs <──BRPOP── Worker
Worker ──SQL──> PostgreSQL/pgvector
Worker ──isolated context──> Chromium
```

- 使用轻量 Redis List，而非在 MVP 引入 Celery。
- API 与 Worker 共享 `insightpilot` 领域包，避免复制状态机。
- Worker 容器使用 Playwright 固定版本、非 root 用户、`init`、IPC 和 seccomp 配置。

## 关键决策

| 日期 | 决策 | 理由 |
|---|---|---|
| 2026-08-13 | 独立 Worker | 隔离长任务与浏览器资源 |
| 2026-08-13 | Redis List | 两三周 MVP 所需的最小可靠队列 |
| 2026-08-13 | 无持久浏览器 Profile | 防止 Cookie、登录态和访客数据跨任务泄漏 |

## 安全边界

- 浏览器访问不可信网页，容器必须以非 root 用户和 sandbox 运行。
- 每任务独立 BrowserContext，`accept_downloads=False`。
- URL 在 DNS 解析前后校验；不绕过验证码。

## 已知限制

- Redis List 版本没有消息可见性超时和死信队列；Worker 崩溃时正在处理的消息需人工重试。
- 当前 Worker 串行消费任务；多实例扩展需要增加任务租约和幂等键。

## 变更历史

### 2026-08-13 - 初始 Worker

**变更内容**：新增 Redis 消费循环与 Playwright 容器。
**变更理由**：隔离长任务和未来云端浏览器资源。
**影响范围**：任务部署拓扑与故障恢复策略。
