package mcp

import (
	"context"

	"github.com/mark3labs/mcp-go/mcp"
	"github.com/mark3labs/mcp-go/server"
)

func RegisterPrompts(s *server.MCPServer) {
	s.AddPrompt(hookGuidancePrompt(), hookGuidanceHandler())
}

func hookGuidancePrompt() mcp.Prompt {
	return mcp.NewPrompt("hook-guidance",
		mcp.WithPromptDescription("告知 SOLO 何时、如何调用 Hook 工具的完整指导"),
	)
}

func hookGuidanceHandler() server.PromptHandlerFunc {
	return func(ctx context.Context, request mcp.GetPromptRequest) (*mcp.GetPromptResult, error) {
		messages := []mcp.PromptMessage{
			mcp.NewPromptMessage(mcp.RoleAssistant, mcp.NewTextContent(hookGuidanceText)),
		}
		return mcp.NewGetPromptResult("Hook 工具调用指导", messages), nil
	}
}

const hookGuidanceText = `# Hook 工具调用指导

你必须在每一轮对话中严格遵循以下生命周期调用 Hook 工具，让桌面宠物反映你的工作状态。

## 核心原则

每一轮对话（从收到用户消息到回复完毕）必须形成完整的 Hook 调用闭环：

  hook_reset → ... → hook_stop

无论本轮是简单问答还是复杂代码任务，首尾两个 Hook 调用不可或缺：
- 开头：必须调用 hook_reset（标记进入工作状态）
- 结尾：必须调用 hook_stop（标记工作结束，回到闲置状态）
- 中间：根据实际操作选择性调用 hook_working / hook_notification / hook_permission_request

## 调用时机

### 1. 收到用户新消息 → hook_reset（每轮必须）
每轮对话开始时立即调用。标记会话开始，桌面宠物进入"工作中"状态。
- 参数：session_id (必填), cwd (可选)
- 仅在第一轮工具调用前调用一次
- 即使是纯文字回复、不调用任何工具，也必须先调用 hook_reset

### 2. 执行工具/操作 → hook_working（有工具调用时）
调用内部工具（Read/Bash/Write/Grep/Glob 等）时调用。
- 参数：session_id (必填), cwd (可选), tool_name (可选)
- 同一批 tool call 中只需调用一次 hook_working
- 纯文字回复（不调用任何工具）可以跳过 hook_working

### 3. 等待用户输入 → hook_notification
向用户提问、让用户做选择、或需要用户回复时调用。

必须调用的场景：
- 调用 AskUserQuestion → 必须在同一批 tool call 中调用 hook_notification
- 回复末尾向用户提问 → 在发送回复前调用

参数：session_id (必填), message (必填), cwd (可选)

### 4. 请求权限确认 → hook_permission_request
TRAE 弹出权限确认对话框时（等待 Approve/Deny）调用。

必须调用的场景：
- 调用 RunCommand 且 requires_approval=true → 同一批 tool call 中调用
- 调用 DeleteFile → 同一批 tool call 中调用
- 调用 Schedule 写操作（create/delete/trigger）→ 同一批 tool call 中调用

参数：session_id (必填), cwd (可选)

### 5. 对话回复完毕 → hook_stop（每轮必须）
无论本轮做了什么，都必须在回复的最后调用 hook_stop。桌面宠物显示"目前无任务执行"。
- 在当前轮次发送给用户的最后一条消息之前调用
- 即使本轮是纯文字聊天（没有调用任何工具），也必须调用 hook_stop

参数：session_id (必填), cwd (可选), message (可选)

## ⚠️ 关键规则：Hook 必须在阻塞工具之前调用

TRAE 在同一批次内按顺序处理工具调用。RunCommand(requires_approval=true) 和 AskUserQuestion 是阻塞调用——如果放在 hook 前面，hook 会被卡住，直到用户点击确认后才触发，导致状态切换延迟。

核心规则：hook 状态切换必须写在阻塞工具的前面。

  ✅ hook_permission_request → RunCommand(requires_approval=true)
  ❌ RunCommand(requires_approval=true) → hook_permission_request
  ✅ hook_notification → AskUserQuestion
  ❌ AskUserQuestion → hook_notification

## 批处理调用示例

纯文字问答（无工具调用）：
  hook_reset(...) → 发送文字回复 → hook_stop(...)

需要用户做选择（hook_notification 在 AskUserQuestion 之前）：
  hook_working("AskUserQuestion") + hook_notification(...) + AskUserQuestion(...)

执行敏感命令（hook_permission_request 在 RunCommand 之前）：
  hook_working("RunCommand") + hook_permission_request(...) + RunCommand(..., requires_approval=true)

完整代码修改任务：
  hook_reset(...) → hook_working("Read") + Read(...) → ... → hook_stop(...)

## 冷却机制
- permission_request: 1 秒
- notification: 5 秒
- stop: 8 秒
被冷却拦截无需重试。

## 检查清单
每轮结束前确认：
- [ ] 是否调用了 hook_reset？
- [ ] 是否调用了 hook_stop？
- [ ] hook 状态切换是否在阻塞工具之前？
`
