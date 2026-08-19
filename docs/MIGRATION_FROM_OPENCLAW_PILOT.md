# 从 OpenClaw Pilot 到 InsightPilot v2

旧仓库以静态 OpenClaw UI bundle 和浏览器悬浮工具为主，且多处错误标记为 “Reverse Engineered”。由于旧 UI 源码来源暂不确定，v2 采取以下治理策略：

- 新增独立品牌 InsightPilot。
- 使用 TypeScript/React/Vite 从零建立可构建 MV3 扩展。
- 使用 FastAPI/Worker/PostgreSQL/Redis 建立独立后端。
- OpenClaw 只保留为可选 Provider，不参与核心架构。
- 旧 bundle 不进入 v2 构建、测试、分发或个人原创成果说明。
- 迁移前完整工作区归档位于本机 `Desktop/InsightPilot-recovery-20260813`，并包含 `SHA256SUMS`。

Git 历史用于保留演进证据；任何旧资产的再引入都必须先确认权属和许可证。
