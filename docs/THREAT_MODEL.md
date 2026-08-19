# Threat model

## 受保护资产

- 模型 API Key 与 OpenClaw Token。
- 用户调研目标、网页正文、来源记录与对话。
- 浏览器标签页、Cookie 和用户登录会话。
- Agent 工具权限与任务审计记录。

## STRIDE 摘要

| 类别 | 场景 | 当前控制 | 剩余风险 |
|---|---|---|---|
| Spoofing | 未授权扩展连接执行器 WS | 仅本地部署边界 | 公网部署前必须增加短期配对令牌 |
| Tampering | 网页注入恶意指令 | 不可信内容分隔、工具白名单 | 模型仍可能生成错误分析 |
| Repudiation | 否认某次批准或工具调用 | approvals、task_steps、task_events | 当前无用户身份签名 |
| Information disclosure | SSRF 访问内网或密钥进入日志 | URL/DNS 校验、环境密钥、结构化日志 | DNS rebinding 仍需网络 egress policy |
| Denial of service | 超长网页、无限任务、搜索阻塞 | 100k 字符、5 页、超时、终态 | 当前无用户级速率限制 |
| Elevation of privilege | Agent 触发表单/下载/删除 | 协议无写工具、Chrome 最小权限 | 新增工具时必须重新评审 |

## 上线前阻断项

- WebSocket 配对认证与连接租约。
- API 用户认证、任务隔离和速率限制。
- 浏览 Worker 出站网络策略与 DNS rebinding 防护。
- 数据加密、保留/删除作业和审计日志保护。
