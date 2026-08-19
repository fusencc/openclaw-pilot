# InsightPilot Extension 设计

## 设计目标

用最小 Chrome 权限实现可审计的只读浏览执行器，并在 MV3 Service Worker 重启后自动重连。

## 方案选择

- 使用 React/Vite 重建可构建源码，不依赖来源未确认的旧 bundle。
- 浏览动作集中在 Service Worker；Content Script 不持有模型密钥。
- 使用 WebSocket 接收工具命令，REST 获取业务状态。
- 不使用 `debugger` 和默认 `<all_urls>`；批准域名后请求 optional host permission。

## 核心组件

```text
Side panel ──REST──> FastAPI
    │
    └── approval ──> chrome.permissions.request

Service Worker <──WebSocket──> Executor bridge
    │
    ├── tabs/scripting: search, navigate, scroll
    └── Content Script: capture_page, extract_links
```

统一工具：`search`、`navigate`、`scroll`、`capture_page`、`extract_links`、`finish_research`。

## 关键决策

| 日期 | 决策 | 理由 |
|---|---|---|
| 2026-08-13 | React + TypeScript + CRXJS | 提供可审查源码、类型和确定性构建 |
| 2026-08-13 | 只读动作白名单 | 防止 Agent 提交表单、下载或删除数据 |
| 2026-08-13 | 域名审批绑定 Chrome 权限 | 产品审批与浏览器真实权限保持一致 |

## 安全边界

- 页面 DOM 和后端命令均视为不可信输入。
- 仅允许 HTTP(S) 导航；未授权 origin 会被执行器拒绝。
- 不实现点击、表单、下载、登录、购买、删除和关闭标签页工具。
- 页面文本使用 `textContent/innerText`，不以 `innerHTML` 渲染。

## 已知限制

- Google/Bing DOM 改版需要更新搜索适配器 fixture。
- 扩展断线使用固定 2 秒重连；尚未实现指数退避。
- 当前 UI 使用短轮询读取任务快照；SSE 接口已提供，后续可切换为事件驱动 UI。

## 变更历史

### 2026-08-13 - InsightPilot v2

**变更内容**：从旧静态 bundle 重建为独立 MV3 源码工程。
**变更理由**：建立原创性、可构建性、最小权限和自动化测试证据。
**影响范围**：扩展 UI、运行时协议、权限模型和构建方式全部更新。
