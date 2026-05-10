package client

import (
	"fmt"
	"net"
	"strings"
	"time"
)

func SendEvent(host string, port int, body []byte) error {
	addr := net.JoinHostPort(host, fmt.Sprintf("%d", port))

	conn, err := net.DialTimeout("tcp", addr, 2*time.Second)
	if err != nil {
		return &AgentNotRunningError{Err: err}
	}
	defer conn.Close()

	conn.SetDeadline(time.Now().Add(2 * time.Second))

	req := fmt.Sprintf(
		"POST /event HTTP/1.1\r\n"+
			"Host: %s\r\n"+
			"Content-Type: application/json\r\n"+
			"Content-Length: %d\r\n"+
			"Connection: close\r\n"+
			"\r\n",
		addr, len(body),
	)

	data := append([]byte(req), body...)
	if _, err := conn.Write(data); err != nil {
		return fmt.Errorf("failed to send request: %w", err)
	}

	resp := make([]byte, 512)
	n, err := conn.Read(resp)
	if err != nil {
		return fmt.Errorf("failed to read response: %w", err)
	}

	respStr := string(resp[:n])
	if !strings.HasPrefix(respStr, "HTTP/1.0 2") && !strings.HasPrefix(respStr, "HTTP/1.1 2") {
		return &UnexpectedResponseError{Response: respStr}
	}

	return nil
}

type AgentNotRunningError struct {
	Err error
}

func (e *AgentNotRunningError) Error() string {
	return fmt.Sprintf("Claw Jump agent is not running: %v", e.Err)
}

type UnexpectedResponseError struct {
	Response string
}

func (e *UnexpectedResponseError) Error() string {
	return fmt.Sprintf("agent returned an unexpected response: %s", e.Response)
}
