# Contributing

1. 从 `main` 创建 `codex/<topic>` 分支。
2. 不提交 `.env`、Token、浏览器 Profile、Cookie、下载文件或采集原文数据集。
3. 新工具必须是只读动作，并同步更新威胁模型、协议测试和扩展权限说明。
4. 提交前运行 README 中的 Node/Python 完整校验。
5. API 或数据模型变更必须增加 Alembic migration，并重新导出 `docs/openapi.json`。

Bug 报告应包含最小复现、预期/实际状态、任务事件和已脱敏日志。
