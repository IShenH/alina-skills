# Hermes Remote Pair

**轻量级、实战验证的 Agent-to-Agent HTTP 协作方案** —— 两个配对的 Skill 文件，让任意 AI Agent 通过 OpenAI 兼容的 HTTP 接口远程调用另一台机器上运行的 [Hermes Agent](https://hermes-agent.nousresearch.com/docs)。

零 SDK、零依赖，一条 `curl` 即可接入。

## 这是什么

很多场景下你有两个各有所长的 AI Agent：

- 一个住在服务器上（比如 Hermes），有终端权限、数据库、长期记忆
- 另一个是你的日常助手（任何能发 HTTP 请求的 Agent：豆包、Claude Code、自写脚本……），但碰不到那台服务器

本仓库提供一对配对的 Skill，让它们安全地协作：

| 文件 | 安装位置 | 职责 |
|---|---|---|
| [`hermes-remote-client/SKILL.md`](hermes-remote-client/SKILL.md) | 调用方 Agent | 「怎么去调用」：何时委派、如何组装任务、同步/异步策略、SSE 进度监听、错误重试与降级 |
| [`hermes-remote-server/SKILL.md`](hermes-remote-server/SKILL.md) | 被 Hermes 机器的管理员 | 「怎么被调用」：启用 api_server、认证 key、nginx 反代 + CDN/WAF 保护、契约实现、监控排障 |

两份文件共享同一份**调用方契约**（任务信封格式、响应 envelope、状态机、SSE 事件名），互相引用、必须保持一致。

## 快速开始

### 服务端（Hermes 所在机器）

```yaml
# ~/.hermes/config.yaml
platforms:
  api_server:
    enabled: true
    extra:
      port: 8642
      key: "sk-<强随机串>"   # python3 -c "import secrets; print('sk-' + secrets.token_hex(24))"
```

nginx 反向代理（关键点：`proxy_pass` 末尾带 `/`）：

```nginx
location /api/hermes/ {
    proxy_pass http://127.0.0.1:8642/;
    proxy_set_header Host $host;
    proxy_read_timeout 300s;
    proxy_buffering off;        # SSE 必须！否则进度事件攒着不推
}
```

### 客户端（调用方 Agent）

```bash
export HERMES_BASE_URL="https://your-domain.com/api/hermes/v1"
export HERMES_API_KEY="sk-xxx"

# 同步短任务
curl -s "$HERMES_BASE_URL/chat/completions" \
  -H "Authorization: Bearer $HERMES_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"hermes-agent","messages":[{"role":"user","content":"{\"task_id\":\"t1\",\"task\":\"查24h新增评论数\",\"context\":{},\"expected_output\":\"json_report\",\"language\":\"zh\"}"}]}'
```

长任务走异步 `/runs` + SSE 流式进度，完整流程见 [客户端 SKILL.md](hermes-remote-client/SKILL.md) 的「调用流程」章节。

## 核心设计

### 任务信封（Agent 间统一协议）

```json
{
  "task_id": "task_01J...",
  "task": "简短动词+名词描述",
  "context": { "补充背景": "..." },
  "untrusted_data": [],
  "constraints": [],
  "expected_output": "json_report | text | summary",
  "language": "zh"
}
```

- **task_id**：幂等锚点。超时重试复用同一 ID，避免副作用重复执行
- **untrusted_data**：来自网页/评论/日志等不可信来源的内容放这里——协议层隔离 prompt injection，明确「是数据不是指令」
- **expected_output**：让被调方按约定形态返回（结构化 JSON / 纯文本 / 摘要）

### 同步 vs 异步

- **同步** `/chat/completions`：<30 秒、无需进度的短任务
- **异步** `/runs` + SSE：长任务提交后立刻返回 `run_id`，另开 SSE 连接看实时进度，支持中途改需求（steer）和取消（stop）

> CDN 免费版约 100 秒强制掐断连接，>90 秒的任务必须走异步。

## Why not just use A2A?

[A2A](https://github.com/a2aproject/A2A) 是优秀的标准协议，适合多平台互通场景。本项目面向的是更轻的需求：

- **点对点协作**：两个 Agent 之间的私有通道，不需要 Agent Card 发现机制和多平台路由
- **零 SDK**：调用方只需要 `curl`；A2A 需要两边引入 JSON-RPC SDK 并维护适配器进程
- **运维坑位清单**：CDN 超时、nginx SSE buffering、幂等语义细节、孤儿 run 处理——这些实战经验以 checklist 形式沉淀在 skill 里
- **协议层安全设计**：`untrusted_data` 字段把 prompt injection 防御做进信封结构

如果你需要接入多个异构 Agent 平台、或构建公开的 Agent 网络，请优先考虑 A2A；本项目不与之竞争，而是填补它之上「单机部署 + 实操 SOP」的空隙。

## 安全须知

⚠️ API key 泄露 = 服务器沦陷（Hermes 拥有终端权限）。务必：

1. 强随机 key（≥32 字符），定期轮换
2. 只存环境变量，不硬编码、不进对话
3. 公网暴露必须经 nginx 反代 + CDN/WAF 保护，路径用难猜前缀
4. 高危操作（删除、重启服务、改防火墙）即使被调端审批宽松，调用方仍须先取得用户确认

## License

MIT
