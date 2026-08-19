# InsightPilot Extension

Chrome MV3 控制端。它把用户的调研目标、域名审批和任务结果连接到 InsightPilot API，并仅执行受控的只读浏览工具。

## 为什么存在

企业调研依赖用户浏览器中的上下文与授权。本模块让 Agent 能读取用户明确批准的网页，同时把模型密钥、任务状态和知识处理留在后端。

## 核心职责

- React 侧栏：创建任务、审批域名、观察状态、查看报告和追问。
- Service Worker：维持 ExtensionExecutor WebSocket，并执行统一工具协议。
- Content Script：清洗正文、截断至 100,000 字符并提取链接。
- 权限治理：Google/Bing 固定授权；其他域名在用户批准时请求 optional host permission。

不负责模型调用、报告生成、持久化和任何网页写操作。

## 快速使用

```bash
pnpm install
pnpm --filter @insightpilot/extension build
```

在 `chrome://extensions` 开启开发者模式，加载 `apps/extension/dist`。默认 API 为 `http://127.0.0.1:8000`。

## 依赖关系

依赖 InsightPilot REST/WebSocket API；被 Chrome 浏览器加载。技术栈为 TypeScript、React、Vite、CRXJS、Vitest。

## 测试

```bash
pnpm --filter @insightpilot/extension test
pnpm --filter @insightpilot/extension typecheck
pnpm --filter @insightpilot/extension lint
```

详见 [DESIGN.md](DESIGN.md)。
