package mcp

import (
	"context"
	"encoding/json"

	"hook-mcp/internal/state"

	"github.com/mark3labs/mcp-go/mcp"
	"github.com/mark3labs/mcp-go/server"
)

func RegisterResources(s *server.MCPServer, hookState *state.HookState) {
	s.AddResource(hookStatusResource(), hookStatusHandler(hookState))
	s.AddResource(hookSessionsResource(), hookSessionsHandler(hookState))
}

func hookStatusResource() mcp.Resource {
	return mcp.NewResource(
		"hook://status",
		"Hook Status",
		mcp.WithResourceDescription("当前 Hook 状态：in_session、last_event、冷却时间戳、Agent 可达性"),
	)
}

func hookStatusHandler(hookState *state.HookState) server.ResourceHandlerFunc {
	return func(ctx context.Context, request mcp.ReadResourceRequest) ([]interface{}, error) {
		status := hookState.Status()
		data, _ := json.MarshalIndent(status, "", "  ")
		textContents := mcp.TextResourceContents{
			ResourceContents: mcp.ResourceContents{
				URI:      "hook://status",
				MIMEType: "application/json",
			},
			Text: string(data),
		}
		return []interface{}{textContents}, nil
	}
}

func hookSessionsResource() mcp.Resource {
	return mcp.NewResource(
		"hook://sessions",
		"Active Sessions",
		mcp.WithResourceDescription("最近 50 条会话记录"),
	)
}

func hookSessionsHandler(hookState *state.HookState) server.ResourceHandlerFunc {
	return func(ctx context.Context, request mcp.ReadResourceRequest) ([]interface{}, error) {
		list := hookState.SessionsList()
		data, _ := json.MarshalIndent(list, "", "  ")
		textContents := mcp.TextResourceContents{
			ResourceContents: mcp.ResourceContents{
				URI:      "hook://sessions",
				MIMEType: "application/json",
			},
			Text: string(data),
		}
		return []interface{}{textContents}, nil
	}
}
