# 简历项目表述

## 当前事实版

**浏览器端 Agent 协同插件｜独立产品设计与功能开发**
围绕网页调研与长文阅读场景，设计 Chrome MV3 浏览器扩展，通过悬浮入口完成当前页面正文提取、结构化上下文注入与 Agent 问答，降低跨工具复制切换成本；实现扩展消息通信、状态持久化及异常恢复，并持续优化不同网页环境下的可用性。旧 OpenClaw UI 和来源未确认代码不作为个人原创技术成果描述。

## InsightPilot 验收后版本

**InsightPilot 企业网页调研 Agent｜独立开发**
基于 TypeScript、React、FastAPI、PostgreSQL/pgvector、Redis 与 Playwright，搭建“搜索—审批—浏览—采集—分析—报告—问答”完整 AI 应用；设计受控 Agent 状态机和双浏览执行器，支持 Google/Bing 检索、跨域授权、任务恢复及最多 5 页自动调研；抽象 OpenAI-compatible/OpenClaw Provider，实现网页分块向量化、证据化对比报告和带来源引用的 RAG 问答；通过 Docker Compose、OpenAPI、CI 与自动化测试保证可复现性。当前本地测试为扩展 18 项、后端 46 项，另有 MV3 Chromium 加载 E2E；覆盖率数字仅在投递前按最新 CI 结果更新。

## 使用约束

目标版只能在 Docker 冷启动、真实模型案例和浏览器人工验收完成后用于正式投递；当前可以用于 GitHub 开发分支说明，但不得声称云端已上线或已有企业客户。
