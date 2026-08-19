# InsightPilot Architecture

## 信任边界

1. 浏览器页面：完全不可信。
2. Chrome 扩展：用户设备上的只读执行边界。
3. API/Worker：可信业务逻辑，但必须验证所有外部输入。
4. 模型 Provider：外部依赖；响应必须按业务 Schema 使用。
5. PostgreSQL/Redis：私有网络依赖，不直接暴露公网。

## 任务时序

```mermaid
sequenceDiagram
  participant U as User
  participant E as Extension
  participant A as API
  participant W as Worker
  participant B as Browser Executor
  participant D as Postgres/pgvector

  U->>E: Create research objective
  E->>A: POST /tasks
  A->>W: plan job
  W->>B: Google/Bing search
  W->>D: candidate approvals
  A-->>E: awaiting_approval
  U->>E: approve domains
  E->>U: Chrome optional permission
  E->>A: approval decisions
  A->>W: run job
  W->>B: navigate + capture (max 5)
  W->>D: sources + chunks + facts
  W->>D: report + citations
  E->>A: RAG question
  A->>D: task-scoped vector Top 8
  A-->>E: answer + source evidence
```

## 故障语义

- 单来源失败不丢弃成功来源，最终状态为 `partial`。
- 全部来源失败为 `failed`。
- 搜索受阻切换另一引擎；均受阻则要求种子 URL。
- 用户取消后不再开始新的采集步骤。
- 事件持久化后通过 SSE 重放，`Last-Event-ID` 控制游标。

## 部署拓扑

本地 Compose 包含 API、Worker、PostgreSQL/pgvector 和 Redis。未来云端使用同样容器边界，但必须增加认证、任务租约、限流、TLS、集中密钥管理和数据保留作业。
