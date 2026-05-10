package mcp

import (
	"hook-mcp/internal/state"

	"github.com/mark3labs/mcp-go/server"
)

func NewMCPServer(serverInfoName, serverInfoVersion string, hookState *state.HookState) *server.MCPServer {
	s := server.NewMCPServer(serverInfoName, serverInfoVersion,
		server.WithResourceCapabilities(false, true),
		server.WithPromptCapabilities(true),
	)

	RegisterTools(s, hookState)
	RegisterResources(s, hookState)
	RegisterPrompts(s)

	return s
}
