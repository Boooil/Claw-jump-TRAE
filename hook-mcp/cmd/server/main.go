package main

import (
	"encoding/json"
	"log"
	"os"

	mcpserver "hook-mcp/internal/mcp"
	"hook-mcp/internal/state"

	"github.com/mark3labs/mcp-go/server"
)

type AgentConfig struct {
	Host      string `json:"host"`
	Port      int    `json:"port"`
	TimeoutMs int    `json:"timeout_ms"`
}

type CooldownConfig struct {
	PermissionRequestSec float64 `json:"permission_request_sec"`
	NotificationSec      float64 `json:"notification_sec"`
	StopSec              float64 `json:"stop_sec"`
	DefaultSec           float64 `json:"default_sec"`
}

type MCPConfig struct {
	Name     string `json:"name"`
	Version  string `json:"version"`
	LogLevel string `json:"log_level"`
}

type Config struct {
	Agent     AgentConfig    `json:"agent"`
	Cooldowns CooldownConfig `json:"cooldowns"`
	MCP       MCPConfig      `json:"mcp"`
}

func loadConfig(path string) (*Config, error) {
	cfg := &Config{
		Agent: AgentConfig{
			Host:      "127.0.0.1",
			Port:      47653,
			TimeoutMs: 2000,
		},
		Cooldowns: CooldownConfig{
			PermissionRequestSec: 1.0,
			NotificationSec:      5.0,
			StopSec:              8.0,
			DefaultSec:           8.0,
		},
		MCP: MCPConfig{
			Name:     "trae-hook-mcp",
			Version:  "1.0.0",
			LogLevel: "info",
		},
	}

	data, err := os.ReadFile(path)
	if err != nil {
		if os.IsNotExist(err) {
			return cfg, nil
		}
		return nil, err
	}

	if err := json.Unmarshal(data, cfg); err != nil {
		return nil, err
	}

	return cfg, nil
}

func main() {
	log.SetFlags(log.LstdFlags | log.Lshortfile)

	configPath := "config/hook_mcp.json"
	if len(os.Args) > 1 {
		configPath = os.Args[1]
	}

	cfg, err := loadConfig(configPath)
	if err != nil {
		log.Fatalf("Failed to load config: %v", err)
	}

	logLevel := cfg.MCP.LogLevel
	if logLevel != "debug" && logLevel != "info" {
		logLevel = "info"
	}
	if logLevel != "debug" {
		log.SetOutput(os.NewFile(0, os.DevNull))
	}

	log.Printf("Starting %s v%s", cfg.MCP.Name, cfg.MCP.Version)

	stateCfg := state.Config{
		AgentHost:          cfg.Agent.Host,
		AgentPort:          cfg.Agent.Port,
		AgentTimeoutMs:     cfg.Agent.TimeoutMs,
		CooldownPermReqSec: cfg.Cooldowns.PermissionRequestSec,
		CooldownNotifSec:   cfg.Cooldowns.NotificationSec,
		CooldownStopSec:    cfg.Cooldowns.StopSec,
		CooldownDefaultSec: cfg.Cooldowns.DefaultSec,
	}

	hookState := state.New(stateCfg)
	mcpServer := mcpserver.NewMCPServer(cfg.MCP.Name, cfg.MCP.Version, hookState)

	log.Println("Hook MCP Server ready, starting STDIO transport")
	if err := server.ServeStdio(mcpServer); err != nil {
		log.Fatalf("Server error: %v", err)
	}
}
