# TRAE SOLO Hook MCP — 基于 Claw Jump 状态机的 MCP Server 设计

## 1. 概述

### 1.1 目标
为 TRAE SOLO 创建一个 MCP Server，通过 MCP 协议模拟 Claude Code 的 Hook 机制，实现对"对话/任务"生命周期的桌面宠物提醒。SOLO 通过调用 MCP Tools 发送事件 → MCP 管理内部状态机（in_session、冷却队列）→ 转发事件到已有的 Claw Jump Agent → Agent 渲染桌面宠物动画。

### 1.2 成功标准
1. TRAE SOLO 能通过 MCP Tools 触发 5 种 Hook 事件（stop/reset/working/notification/permission_request）
2. MCP 内部正确维护会话状态和冷却机制
3. 状态合法时转发事件到 Claw Jump Agent（127.0.0.1:47653），桌面宠物正确响应
4. MCP Resources 暴露当前状态供 SOLO 查询
5. MCP Prompts 引导 SOLO 在正确时机自动调用工具

### 1.3 架构定位
**Option B: MCP 作为完整状态机 + 桥接层**

```
┌──────────┐   MCP Tools     ┌──────────────┐   HTTP POST    ┌─────────────────┐
│ TRAE     │ ──────────────> │ Hook MCP     │ ────────────> │ Claw Jump Agent │
│ SOLO     │ <────────────── │ Server (Go)  │ <──────────── │ (Python)        │
│          │   Resources     │              │   202 Accepted │ 127.0.0.1:47653 │
└──────────┘                 └──────────────┘                └────────┬────────┘
                               │  ┌─────────────┐                      │
                               │  │ State Machine│                    │
                               │  │ - in_session │                    │
                               │  │ - cooldowns  │                    │
                               │  └─────────────┘              ┌──────▼──────┐
                               └──────────────────────────────│ Tkinter     │
                                                              │ Desktop Pet │
                                                              └─────────────┘
```

## 2. 当前代码库状态

### 2.1 已有资产（claw-jump-for-windows_TRAE/）

| 组件 | 路径 | 语言 | 作用 |
|------|------|------|------|
| Hook 二进制 | `claw-jump-go-v2/cmd/hook/main.go` | Go | Claude Code stdin → Payload → POST Agent |
| Payload 结构 | `claw-jump-go-v2/internal/event/event.go` | Go | 事件类型定义、JSON 序列化 |
| HTTP 客户端 | `claw-jump-go-v2/internal/client/client.go` | Go | Raw TCP POST 到 Agent |
| Agent 入口 | `claw-jump-go-v2/agent/claw_jump_agent.py` | Python | HTTP Server + 状态机 + 桌面宠物 |
| HTTP Server | `portable/agent/cj_server.py` | Python | POST /event → callback |
| 桌面覆盖层 | `portable/agent/cj_overlay.py` | Python | Tkinter 窗口 + 跳跃动画 + TRAE 机器人 |
| 公共 Hook | `portable/hooks/claw_jump_common.py` | Python | stdin 解析 → send_event() |
| Hook 脚本 | `portable/hooks/claw_jump_*.py` | Python | 各事件 Hook 入口 |

### 2.2 Hook 状态机（Agent 端，Python）

```
事件 → handle_event(payload):
  ┌─ "reset"              → in_session=true, overlay.set_working()
  ├─ "working"            → overlay.set_working()
  ├─ "permission_request" → if in_session: overlay.set_waiting_user("")
  ├─ "notification"       → if in_session: overlay.set_waiting_user(message)
  ├─ "stop"               → in_session=false, overlay.set_completed()
  └─ "test"               → overlay.set_completed()

冷却: _should_display(payload, last_stop_by_session)
  permission_request: 1s cooldown per (event_name:session_id)
  notification:       5s
  stop:               8s
  无 session_id:      总是显示
```

### 2.3 Event Payload 结构（从 event.go）

```go
type Payload struct {
    Event             string `json:"event"`              // "stop"|"reset"|"notification"|"permission_request"|"working"
    SessionID         string `json:"sessionId"`
    CWD               string `json:"cwd"`
    TranscriptPath    string `json:"transcriptPath"`
    HookEventName     string `json:"hookEventName"`
    SourceApp         string `json:"sourceApp"`
    TerminalTTY       string `json:"terminalTTY"`
    TerminalSessionID string `json:"terminalSessionId"`
    Timestamp         string `json:"timestamp"`
    Platform          string `json:"platform"`
    Message           string `json:"message,omitempty"`   // notification event only
}
```

## 3. 设计方案

### 3.1 项目结构

```
TRAE_hookMCP/
├── hook-mcp/                    # 新建：MCP Server 目录
│   ├── cmd/
│   │   └── server/
│   │       └── main.go          # MCP STDIO 入口
│   ├── internal/
│   │   ├── event/               # 从 claw-jump-go-v2/internal/event/ 复制
│   │   │   └── event.go
│   │   ├── client/              # 从 claw-jump-go-v2/internal/client/ 复制
│   │   │   └── client.go
│   │   ├── state/               # 新建：状态机模块
│   │   │   └── state.go
│   │   └── mcp/                 # 新建：MCP 协议处理
│   │       ├── server.go        # STDIO JSON-RPC 服务
│   │       ├── tools.go         # MCP Tool 定义
│   │       ├── resources.go     # MCP Resource 定义
│   │       └── prompts.go       # MCP Prompt 定义
│   ├── go.mod
│   └── Makefile
├── config/
│   └── hook_mcp.json            # MCP 配置（Agent 端口、冷却时间等）
└── claw-jump-for-windows_TRAE/  # 不变：桌面宠物 Agent
```

### 3.2 MCP 协议实现

使用 `github.com/mark3labs/mcp-go` 库实现 MCP 协议，减少样板代码。

### 3.3 MCP Tools（5 个，镜像 Hook 事件）

| Tool Name | 说明 | SOLO 调用时机 | 参数 |
|-----------|------|---------------|------|
| `hook_stop` | 对话/任务完成 | SOLO 完成最终响应时 | session_id, cwd?, message? |
| `hook_reset` | 用户提交新提示 | SOLO 开始新一轮处理时 | session_id, cwd? |
| `hook_working` | 正在执行操作 | SOLO 开始调用内部工具时 | session_id, cwd?, tool_name? |
| `hook_notification` | 需要用户输入 | SOLO 需要等待用户回复时 | session_id, message, cwd? |
| `hook_permission_request` | 请求权限 | SOLO 需要确认敏感操作时 | session_id, cwd? |

**Tool 输入 Schema 设计**:

```json
{
  "name": "hook_stop",
  "description": "通知 Hook 系统：SOLO 已完成当前对话响应。触发桌面宠物跳跃动画显示'目前无任务执行'。",
  "inputSchema": {
    "type": "object",
    "properties": {
      "session_id": {"type": "string", "description": "会话ID，用于冷却控制"},
      "cwd": {"type": "string", "description": "当前工作目录"},
      "message": {"type": "string", "description": "可选的完成消息，如'代码重构完成'"}
    },
    "required": ["session_id"]
  }
}
```

其余工具类似设计（略）。

### 3.4 MCP Resources（2 个）

| Resource URI | 说明 | 返回内容 |
|-------------|------|---------|
| `hook://status` | 当前 Hook 状态 | in_session bool, last_events map, cooldown_timestamps |
| `hook://sessions` | 活跃会话列表 | 最近 50 条会话记录 |

**Resource 返回格式** (hook://status):

```json
{
  "in_session": true,
  "session_id": "abc-123",
  "last_event": "working",
  "last_event_time": "2025-01-01T12:00:00+08:00",
  "cooldowns": {
    "stop:abc-123": "2025-01-01T12:00:00+08:00",
    "notification:abc-123": "2025-01-01T11:59:55+08:00"
  },
  "agent_reachable": true
}
```

### 3.5 MCP Prompts（1 个）

| Prompt Name | 说明 |
|------------|------|
| `hook-guidance` | 告知 SOLO 何时、如何调用 Hook 工具的完整指导 |

**Prompt 内容要点**:
- 每次开始处理用户请求时：调用 `hook_reset` 标记会话开始
- 在执行工具/操作期间：调用 `hook_working`
- 需要等待用户输入时：调用 `hook_notification` 并附上消息
- 请求执行敏感操作时：调用 `hook_permission_request`
- 对话/任务完成时：调用 `hook_stop` 并附上摘要

### 3.6 状态机实现（state.go）

```go
type HookState struct {
    mu              sync.RWMutex
    InSession       bool
    CurrentSession  string
    LastStopByKey   map[string]time.Time  // key: "event_name:session_id" → timestamp
    AgentPort       int                   // default: 47653
    AgentTimeout    time.Duration         // default: 2s
}
```

**核心方法**:
- `HandleEvent(payload *event.Payload) (shouldForward bool)`: 处理事件，更新状态，返回是否应转发到 Agent
- `ShouldDisplay(payload *event.Payload) bool`: 检查冷却（与 Python `_should_display` 逻辑一致）
- `UpdateCooldown(payload *event.Payload)`: 更新冷却时间戳
- `Reset()`: 重置状态（用于 `hook_reset`）
- `Status() *StatusResponse`: 返回当前状态快照

**冷却规则**（与 Python Agent 一致）:

| 事件 | 冷却时间 |
|------|---------|
| permission_request | 1 秒 |
| notification | 5 秒 |
| stop | 8 秒 |

### 3.7 事件转发（client.go）

复用 `claw-jump-go-v2/internal/client/` 中的 `SendEvent(port, body)` 函数：
- 构建原始 TCP HTTP 请求（非 net/http，保持轻量）
- 2 秒连接超时
- 2 秒读写超时
- 检查 HTTP 2xx 响应
- 返回 `AgentNotRunningError` 或 `UnexpectedResponseError`

### 3.8 MCP 工具处理流程

```
SOLO calls hook_stop(session_id="abc", message="代码重构完成")
  │
  ▼
Tool Handler (tools.go):
  1. 构建 event.Payload{Event:"stop", SessionID:"abc", Message:"代码重构完成", ...}
  2. 调用 state.HandleEvent(payload)
     ├─ 检查冷却 → 如果冷却中，跳过转发
     └─ 更新状态:
        ├─ in_session = false
        └─ 记录冷却时间戳
  3. 如果 shouldForward:
     ├─ 序列化 Payload 为 JSON
     ├─ client.SendEvent(47653, body)
     └─ 记录转发结果
  4. 返回工具结果:
     {
       "forwarded": true/false,
       "agent_status": "reachable/unreachable",
       "state": "idle",
       "cooldown_active": false,
       "message": "事件已转发" 或 "冷却中，已跳过"
     }
```

## 4. 关键技术决策

| 决策 | 选择 | 理由 |
|------|------|------|
| 架构 | MCP 管理状态机 + 桥接 Agent | 不修改已有 Agent，MCP 作为智能中间层 |
| 语言 | Go | 复用 event/client 代码，零依赖二进制，启动快 |
| MCP 库 | mark3labs/mcp-go | 成熟的 Go MCP SDK，支持 STDIO |
| 事件转发 | Raw TCP（不依赖 net/http） | 与已有 Agent 协议兼容，最小化开销 |
| 冷却逻辑 | 完全复刻 Python Agent | 避免重复触发，用户体验一致 |
| 触发方式 | Tools + Resources + Prompts | SOLO 可自主调用、查询状态、获取指导 |

## 5. 实现步骤

### Phase 1: 项目骨架 (Go Module + 目录结构)
1. 创建 `hook-mcp/` 目录
2. 初始化 Go module (`go mod init hook-mcp`)
3. 添加依赖 `github.com/mark3labs/mcp-go`
4. 创建目录结构 `cmd/server/`, `internal/{event,client,state,mcp}/`
5. 创建 `Makefile`

### Phase 2: 复用事件和客户端代码
1. 从 `claw-jump-go-v2/internal/event/event.go` 复制到 `hook-mcp/internal/event/`
2. 从 `claw-jump-go-v2/internal/client/client.go` 复制到 `hook-mcp/internal/client/`
3. 调整 import 路径，确保独立编译通过

### Phase 3: 状态机实现
1. 实现 `internal/state/state.go`
   - `HookState` 结构体 + 锁
   - `HandleEvent()` 方法
   - `ShouldDisplay()` / `UpdateCooldown()` 方法
   - `Status()` 方法
2. 编写 `internal/state/state_test.go` 测试冷却逻辑

### Phase 4: MCP 协议层实现
1. 实现 `internal/mcp/server.go` — STDIO 传输 + MCP Server 初始化
2. 实现 `internal/mcp/tools.go` — 5 个 Tool 定义 + Handler
3. 实现 `internal/mcp/resources.go` — 2 个 Resource 定义 + Handler
4. 实现 `internal/mcp/prompts.go` — 1 个 Prompt 定义 + Handler

### Phase 5: 入口 + 配置 + 编译
1. 实现 `cmd/server/main.go` — 组装各部分，启动 MCP Server
2. 创建 `config/hook_mcp.json` 配置文件
3. 编写 `Makefile`（build, test, cross-compile）
4. 交叉编译各平台二进制

### Phase 6: 集成测试
1. 启动 Claw Jump Agent（python claw_jump_agent.py）
2. 启动 MCP Server（hook-mcp-server.exe）
3. 使用 MCP Inspector 或手动测试工具调用
4. 验证桌面宠物正确响应每个事件
5. 验证冷却机制

## 6. 配置文件

`config/hook_mcp.json`:

```json
{
  "agent": {
    "host": "127.0.0.1",
    "port": 47653,
    "timeout_ms": 2000
  },
  "cooldowns": {
    "permission_request_sec": 1.0,
    "notification_sec": 5.0,
    "stop_sec": 8.0,
    "default_sec": 8.0
  },
  "mcp": {
    "name": "trae-hook-mcp",
    "version": "1.0.0",
    "log_level": "info"
  }
}
```

## 7. Go Module 依赖

```
module hook-mcp

go 1.22

require github.com/mark3labs/mcp-go v0.8.0  // MCP SDK
```

## 8. TRAE SOLO 注册配置

在 TRAE SOLO 的 MCP 配置中注册：

```json
{
  "mcpServers": {
    "trae-hook": {
      "command": "E:\\Code_WorkSpace\\TRAE_hookMCP\\hook-mcp\\bin\\hook-mcp-server.exe",
      "args": [],
      "env": {}
    }
  }
}
```

## 9. 验证步骤

1. **编译验证**: `cd hook-mcp && make build` — 无错误
2. **单元测试**: `cd hook-mcp && make test` — 冷却逻辑测试通过
3. **手动测试**: 启动 Agent → 启动 MCP Server → 用 CLI 发送工具调用 → 观察桌面宠物
4. **SOLO 集成**: 在 SOLO 中注册 MCP → 发起对话 → 验证 SOLO 自动调用 Hook 工具

## 10. 边界条件与风险

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| Agent 未运行 | 桌面宠物不显示 | MCP 仍返回正常结果，标记 `agent_reachable: false` |
| 冷却误拦 | 重要事件被跳过 | 区分事件类型，permission_request 冷却仅 1s |
| SOLO 不调用工具 | Hook 形同虚设 | Prompts 提供清晰指导；未来可考虑服务端自动检测 |
| MCP Protocol 版本变化 | 兼容性问题 | 使用成熟的 mcp-go SDK 跟随协议更新 |
