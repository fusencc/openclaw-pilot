# InsightPilot API 设计

## 设计目标

实现一个可恢复、可审计、证据优先的网页调研 Agent；任何跨域访问都必须来自显式审批。

## 方案选择

- FastAPI + Pydantic 提供契约和 OpenAPI。
- SQLAlchemy + Alembic 管理任务、步骤、来源、分块、事实、报告、会话和事件。
- PostgreSQL/pgvector 对任务内分块做余弦检索，Top-K 固定为 8。
- Redis List 同时承载任务队列与跨进程 ExtensionExecutor 命令回执。
- Provider 为端口适配器；OpenClaw 只是可选实现。

## 数据流

```text
Task → search plan → approvals → capture (≤5 pages)
     → clean/chunk (900 tokens, overlap 120)
     → embeddings + facts → evidence report → RAG answer
```

单页正文上限 100,000 字符。每个结论引用 `source_id`、URL 和原文片段；无证据时返回“当前资料不足”。

## API 边界

- REST 管理任务、审批、取消、报告、问答和 Demo Session。
- SSE 发送持久化任务事件。
- WebSocket 只传输 ExtensionExecutor 工具命令与回执。
- `/healthz` 仅表示进程存活；`/readyz` 验证数据库和 Broker。

## 威胁模型与安全决策

| 威胁 | 控制 |
|---|---|
| SSRF/云元数据访问 | 仅 HTTP(S)，拒绝凭据、本机、私网、保留地址；Playwright 导航前后均校验 |
| 网页间接 Prompt 注入 | 网页包裹为不可信参考资料；工具调用只来自状态机白名单 |
| Agent 越权写操作 | 工具协议不定义 click、submit、download、delete、login |
| 跨任务数据泄漏 | 向量检索必须以 `task_id` 过滤 |
| 密钥泄漏 | 密钥仅从环境变量读取，不写事件、日志和响应 |
| 搜索验证码 | 标记失败并切换引擎；禁止绕过验证 |

## 已知限制

- MVP 无账号、多租户和 RBAC，仅适用于可信本地环境或隔离 Demo。
- SQLite 测试使用 Python 余弦计算；生产 PostgreSQL 使用 pgvector 运算符。
- Demo Session 当前提供会话 ID、Mock 标识和 30 分钟清理，不是完整公开多租户产品。
- 搜索引擎页面自动化可能受地区、验证码和 DOM 更新影响。

## 变更历史

### 2026-08-13 - InsightPilot v2

**变更内容**：新增状态机、Provider、双执行器、审批、证据模型、报告、RAG、观测和安全控制。
**变更理由**：把单页工具升级为可解释的企业调研闭环。
**影响范围**：API、数据结构、部署和扩展协议。
