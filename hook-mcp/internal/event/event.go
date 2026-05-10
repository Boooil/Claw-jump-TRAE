package event

import (
	"encoding/json"
	"time"
)

const (
	EventStop              = "stop"
	EventReset             = "reset"
	EventNotification      = "notification"
	EventPermissionRequest = "permission_request"
	EventWorking           = "working"
)

const DefaultPort = 47653

type Payload struct {
	Event             string `json:"event"`
	SessionID         string `json:"sessionId"`
	CWD               string `json:"cwd"`
	TranscriptPath    string `json:"transcriptPath"`
	HookEventName     string `json:"hookEventName"`
	SourceApp         string `json:"sourceApp"`
	TerminalTTY       string `json:"terminalTTY"`
	TerminalSessionID string `json:"terminalSessionId"`
	Timestamp         string `json:"timestamp"`
	Platform          string `json:"platform"`
	Message           string `json:"message,omitempty"`
}

func BuildPayload(eventName, sessionID, cwd, message, toolName string) *Payload {
	p := &Payload{
		Event:     eventName,
		SessionID: sessionID,
		CWD:       cwd,
		Timestamp: time.Now().Format(time.RFC3339),
		Platform:  "mcp",
		SourceApp: "TRAE_SOLO",
	}

	if eventName == EventWorking && toolName != "" {
		p.HookEventName = toolName
	}

	if eventName == EventStop && message != "" {
		p.Message = message
	}

	if eventName == EventNotification && message != "" {
		p.Message = message
	}

	return p
}

func (p *Payload) Marshal() ([]byte, error) {
	return json.Marshal(p)
}
