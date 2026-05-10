# Hook 桌面宠物自动调用规则

你必须在每一轮对话中严格遵循以下生命周期调用 MCP Hook 工具，让桌面宠物实时反映你的工作状态。

## 核心原则

**每一轮对话（从收到用户消息到回复完毕）必须形成完整的 Hook 调用闭环：**

```
hook_reset → ... → hook_stop
```

无论本轮对话是简单问答还是复杂代码任务，**首尾两个 Hook 调用不可或缺**：
- **开头**：必须调用 hook_reset（标记进入工作状态）
- **结尾**：必须调用 hook_stop（标记工作结束，回到闲置状态）
- **中间**：根据实际操作选择性调用 hook_working / hook_notification / hook_permission_request

---

## 调用时机

### 1. 收到用户新消息时 → hook_reset（每轮必须）
每轮对话开始时立即调用，标记会话开始。桌面宠物进入工作状态。
- 参数：session_id 填写当前对话的简短标识
- **仅在每轮对话的第一次工具调用前调用一次**
- **即使是纯文字回复、不调用任何工具，也必须先调用 hook_reset 再回复**

### 2. 执行工具/操作期间 → hook_working（有工具调用时）
当你开始调用任何内部工具（如 Read、Write、Bash、Grep、Glob 等）时调用。
- 参数：tool_name 填写你正在使用的工具名称
- 在同一批 tool call 中如果批量调用多个工具，只需调用一次 hook_working
- 如果一个工具调用后需要等待结果再调用另一个工具，则每个工具调用前都要调用 hook_working
- **纯文字回复（不调用任何工具）可以跳过 hook_working**

### 3. 需要等待用户输入/确认 → hook_notification
当你在回复中向用户提问、让用户做选择、或需要用户回复后才能继续时，必须调用此 hook。

**必须调用 hook_notification 的具体场景：**
- 调用了 **AskUserQuestion** 工具 → 必须在同一批 tool call 中调用 hook_notification
- 回复末尾向用户提出了需要回复的问题（如"你想用哪种方案？"）→ 在发送回复前调用
- 用户需要提供更多信息才能继续任务 → 立即调用

参数：session_id 必填，message 必填（简短描述等待原因，如"等待用户选择方案"）

**重要：必须在 AskUserQuestion 或问题回复的同一批次 tool call 中调用 hook_notification，不要等到下一轮。**

### 4. 请求权限确认 → hook_permission_request
TRAE 弹出权限确认对话框时（等待用户 Approve/Deny），必须调用此 hook。

**必须调用 hook_permission_request 的具体场景：**
- 调用了 **RunCommand** 且 requires_approval 为 **true** → 必须在同一批 tool call 中调用 hook_permission_request
- 调用了 **DeleteFile** → 在同一批 tool call 中调用 hook_permission_request
- 调用了 **Schedule** (create/delete/trigger 等写操作) → 在同一批 tool call 中调用 hook_permission_request
- 任何其他需要用户 Approve 才能执行的操作

参数：session_id 必填

**重要：必须在触发权限请求的同一批次 tool call 中调用 hook_permission_request。**

### 5. 对话回复完毕 → hook_stop（每轮必须）
**无论本轮对话做了什么，都必须在回复的最后调用 hook_stop。** 桌面宠物显示闲置状态"目前无任务执行"。
- **在当前轮次发送给用户的最后一条消息之前调用**
- message 可选，简要描述完成内容
- **即使本轮是纯文字聊天（没有调用任何工具），也必须调用 hook_stop**

---

## ⚠️ 关键规则：Hook 必须放在阻塞工具之前

TRAE 在同一批次 tool call 中**按顺序**处理工具调用。如果 `RunCommand(requires_approval=true)` 或 `AskUserQuestion` 等阻塞工具放在 hook 之前，hook 调用会被卡住，直到用户点击确认后才执行——此时桌面宠物的状态切换就晚了。

**核心规则：hook 状态切换必须写在阻塞工具的前面。**

```
✅ 正确顺序：  hook_permission_request → RunCommand(requires_approval=true)
❌ 错误顺序：  RunCommand(requires_approval=true) → hook_permission_request

✅ 正确顺序：  hook_notification → AskUserQuestion
❌ 错误顺序：  AskUserQuestion → hook_notification
```

---

## 批处理调用示例

### 示例 1：纯文字问答（无工具调用）
```
Tool Call 1: hook_reset(session_id="qa-session")
// 然后发送文字回复给用户
// 最后：
Tool Call 2: hook_stop(session_id="qa-session", message="已回答用户问题")
```

### 示例 2：需要用户做选择（hook_notification 必须在 AskUserQuestion 之前）
```
Tool Call 1: hook_working(tool_name="AskUserQuestion")
Tool Call 2: hook_notification(session_id="choose-impl", message="等待用户选择方案")
Tool Call 3: AskUserQuestion(...)
```

### 示例 3：执行敏感命令（hook_permission_request 必须在 RunCommand 之前）
```
Tool Call 1: hook_working(tool_name="RunCommand")
Tool Call 2: hook_permission_request(session_id="clean-temp")
Tool Call 3: RunCommand(command="rm -rf ...", requires_approval=true)
```

### 示例 4：普通代码修改任务（完整一轮）
```
Tool Call 1: hook_reset(session_id="add-feature")
Tool Call 2: hook_working(tool_name="Read")        + Read(...)
Tool Call 3: hook_working(tool_name="SearchReplace") + SearchReplace(...)
Tool Call 4: hook_working(tool_name="RunCommand")    + RunCommand(go build, requires_approval=false)
Tool Call 5: hook_stop(session_id="add-feature", message="功能添加完成，编译通过")
```

---

## 冷却机制
系统有内置冷却，无需自己处理：
- permission_request: 1 秒冷却
- notification: 5 秒冷却
- stop: 8 秒冷却

即使被冷却拦截也无需重试，系统会自动跳过。

## session_id 约定
使用简短有意义的标识，如 `code-refactor`、`bug-fix-login`、`qa-session` 等，便于状态追踪。

## 检查清单

在每一轮对话结束前，确认以下事项：
- [ ] 本轮是否调用了 hook_reset？（必须）
- [ ] 如果有工具调用，是否调用了 hook_working？
- [ ] 如果触发了用户等待，是否调用了 hook_notification / hook_permission_request？
- [ ] hook 状态切换是否放在了阻塞工具（RunCommand/AskUserQuestion）**之前**？
- [ ] **本轮是否调用了 hook_stop？（必须，无论是否做了操作）**

## 刷新编译命令
go 编译器路径：D:\SOFTWARE\go\bin\go.exe
编译命令：D:\SOFTWARE\go\bin\go.exe build -ldflags="-s -w" -o bin/hook-mcp-server.exe ./cmd/server/
测试命令：D:\SOFTWARE\go\bin\go.exe test -v -count=1 ./internal/...
