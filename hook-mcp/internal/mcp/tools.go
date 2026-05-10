package mcp

import (
	"context"
	"encoding/json"
	"fmt"
	"log"

	"hook-mcp/internal/client"
	"hook-mcp/internal/event"
	"hook-mcp/internal/state"

	"github.com/mark3labs/mcp-go/mcp"
	"github.com/mark3labs/mcp-go/server"
)

func RegisterTools(s *server.MCPServer, hookState *state.HookState) {
	s.AddTool(hookStopTool(), hookStopHandler(hookState))
	s.AddTool(hookResetTool(), hookResetHandler(hookState))
	s.AddTool(hookWorkingTool(), hookWorkingHandler(hookState))
	s.AddTool(hookNotificationTool(), hookNotificationHandler(hookState))
	s.AddTool(hookPermissionRequestTool(), hookPermissionRequestHandler(hookState))
}

func hookStopTool() mcp.Tool {
	return mcp.NewTool("hook_stop",
		mcp.WithDescription("通知 Hook 系统：SOLO 已完成当前对话响应。触发桌面宠物跳跃动画显示'目前无任务执行'。"),
		mcp.WithString("session_id",
			mcp.Required(),
			mcp.Description("会话ID，用于冷却控制"),
		),
		mcp.WithString("cwd",
			mcp.Description("当前工作目录"),
		),
		mcp.WithString("message",
			mcp.Description("可选的完成消息，如'代码重构完成'"),
		),
	)
}

func hookStopHandler(hookState *state.HookState) server.ToolHandlerFunc {
	return func(ctx context.Context, request mcp.CallToolRequest) (*mcp.CallToolResult, error) {
		args := request.Params.Arguments
		sessionID := getStringArg(args, "session_id")
		cwd := getStringArg(args, "cwd")
		message := getStringArg(args, "message")

		payload := event.BuildPayload(event.EventStop, sessionID, cwd, message, "")
		result := hookState.HandleEvent(payload)

		return buildToolResult(payload, result, "stop", hookState)
	}
}

func hookResetTool() mcp.Tool {
	return mcp.NewTool("hook_reset",
		mcp.WithDescription("通知 Hook 系统：用户提交了新提示，开始新一轮对话处理。触发桌面宠物进入工作状态。"),
		mcp.WithString("session_id",
			mcp.Required(),
			mcp.Description("会话ID，用于冷却控制"),
		),
		mcp.WithString("cwd",
			mcp.Description("当前工作目录"),
		),
	)
}

func hookResetHandler(hookState *state.HookState) server.ToolHandlerFunc {
	return func(ctx context.Context, request mcp.CallToolRequest) (*mcp.CallToolResult, error) {
		args := request.Params.Arguments
		sessionID := getStringArg(args, "session_id")
		cwd := getStringArg(args, "cwd")

		payload := event.BuildPayload(event.EventReset, sessionID, cwd, "", "")
		result := hookState.HandleEvent(payload)

		return buildToolResult(payload, result, "reset", hookState)
	}
}

func hookWorkingTool() mcp.Tool {
	return mcp.NewTool("hook_working",
		mcp.WithDescription("通知 Hook 系统：SOLO 正在执行工具调用或处理操作。触发桌面宠物显示工作中状态。"),
		mcp.WithString("session_id",
			mcp.Required(),
			mcp.Description("会话ID，用于冷却控制"),
		),
		mcp.WithString("cwd",
			mcp.Description("当前工作目录"),
		),
		mcp.WithString("tool_name",
			mcp.Description("当前正在执行的工具名称，如'Read'、'Bash'等"),
		),
	)
}

func hookWorkingHandler(hookState *state.HookState) server.ToolHandlerFunc {
	return func(ctx context.Context, request mcp.CallToolRequest) (*mcp.CallToolResult, error) {
		args := request.Params.Arguments
		sessionID := getStringArg(args, "session_id")
		cwd := getStringArg(args, "cwd")
		toolName := getStringArg(args, "tool_name")

		payload := event.BuildPayload(event.EventWorking, sessionID, cwd, "", toolName)
		result := hookState.HandleEvent(payload)

		return buildToolResult(payload, result, "working", hookState)
	}
}

func hookNotificationTool() mcp.Tool {
	return mcp.NewTool("hook_notification",
		mcp.WithDescription("通知 Hook 系统：SOLO 需要等待用户输入或回复。触发桌面宠物显示等待用户状态。"),
		mcp.WithString("session_id",
			mcp.Required(),
			mcp.Description("会话ID，用于冷却控制"),
		),
		mcp.WithString("message",
			mcp.Required(),
			mcp.Description("等待用户的消息描述，如'需要用户确认是否继续'"),
		),
		mcp.WithString("cwd",
			mcp.Description("当前工作目录"),
		),
	)
}

func hookNotificationHandler(hookState *state.HookState) server.ToolHandlerFunc {
	return func(ctx context.Context, request mcp.CallToolRequest) (*mcp.CallToolResult, error) {
		args := request.Params.Arguments
		sessionID := getStringArg(args, "session_id")
		message := getStringArg(args, "message")
		cwd := getStringArg(args, "cwd")

		payload := event.BuildPayload(event.EventNotification, sessionID, cwd, message, "")
		result := hookState.HandleEvent(payload)

		return buildToolResult(payload, result, "notification", hookState)
	}
}

func hookPermissionRequestTool() mcp.Tool {
	return mcp.NewTool("hook_permission_request",
		mcp.WithDescription("通知 Hook 系统：SOLO 需要用户权限确认（如执行敏感命令）。触发桌面宠物显示等待权限状态。"),
		mcp.WithString("session_id",
			mcp.Required(),
			mcp.Description("会话ID，用于冷却控制"),
		),
		mcp.WithString("cwd",
			mcp.Description("当前工作目录"),
		),
	)
}

func hookPermissionRequestHandler(hookState *state.HookState) server.ToolHandlerFunc {
	return func(ctx context.Context, request mcp.CallToolRequest) (*mcp.CallToolResult, error) {
		args := request.Params.Arguments
		sessionID := getStringArg(args, "session_id")
		cwd := getStringArg(args, "cwd")

		payload := event.BuildPayload(event.EventPermissionRequest, sessionID, cwd, "", "")
		result := hookState.HandleEvent(payload)

		return buildToolResult(payload, result, "permission_request", hookState)
	}
}

func buildToolResult(payload *event.Payload, result state.HandleResult, eventType string, hookState *state.HookState) (*mcp.CallToolResult, error) {
	cfg := hookState.Config()

	if result.CoolingDown {
		msg := fmt.Sprintf("冷却中（%.1f秒剩余），事件已跳过", result.CooldownRemain)
		return mcp.NewToolResultText(msg), nil
	}

	body, err := payload.Marshal()
	if err != nil {
		return mcp.NewToolResultText(fmt.Sprintf("序列化事件失败: %v", err)), nil
	}

	sendErr := client.SendEvent(cfg.AgentHost, cfg.AgentPort, body)

	agentStatus := "reachable"
	statusMsg := fmt.Sprintf("事件 %s 已转发", eventType)

	if sendErr != nil {
		agentStatus = "unreachable"
		switch e := sendErr.(type) {
		case *client.AgentNotRunningError:
			statusMsg = fmt.Sprintf("事件 %s 未转发：Claw Jump Agent 未运行", eventType)
			log.Printf("Agent not running: %v", e)
		case *client.UnexpectedResponseError:
			statusMsg = fmt.Sprintf("事件 %s 转发异常：Agent 返回非预期响应", eventType)
			log.Printf("Unexpected response: %v", e)
		default:
			statusMsg = fmt.Sprintf("事件 %s 转发失败: %v", eventType, sendErr)
			log.Printf("Send error: %v", sendErr)
		}
	}

	resultJSON, _ := json.Marshal(map[string]interface{}{
		"event":         eventType,
		"forwarded":     sendErr == nil,
		"agent_status":  agentStatus,
		"in_session":    hookState.InSession,
		"cooldown_active": result.CoolingDown,
		"message":       statusMsg,
	})

	return mcp.NewToolResultText(string(resultJSON)), nil
}

func getStringArg(args map[string]interface{}, key string) string {
	v, ok := args[key]
	if !ok {
		return ""
	}
	s, ok := v.(string)
	if !ok {
		return ""
	}
	return s
}
