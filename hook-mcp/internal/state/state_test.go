package state

import (
	"testing"
	"time"

	"hook-mcp/internal/event"
)

func TestHandleEvent_Reset(t *testing.T) {
	s := New(DefaultConfig())
	payload := &event.Payload{
		Event:     event.EventReset,
		SessionID: "session-1",
	}

	result := s.HandleEvent(payload)
	if !result.ShouldForward {
		t.Error("reset should always forward")
	}
	if !s.InSession {
		t.Error("reset should set in_session to true")
	}
}

func TestHandleEvent_Stop(t *testing.T) {
	s := New(DefaultConfig())
	s.InSession = true

	payload := &event.Payload{
		Event:     event.EventStop,
		SessionID: "session-1",
	}

	result := s.HandleEvent(payload)
	if !result.ShouldForward {
		t.Error("first stop should forward")
	}
	if s.InSession {
		t.Error("stop should set in_session to false")
	}
}

func TestHandleEvent_StopCooldown(t *testing.T) {
	s := New(DefaultConfig())
	s.InSession = true

	payload := &event.Payload{
		Event:     event.EventStop,
		SessionID: "session-1",
	}

	result1 := s.HandleEvent(payload)
	if !result1.ShouldForward {
		t.Error("first stop should forward")
	}

	result2 := s.HandleEvent(payload)
	if result2.ShouldForward {
		t.Error("second stop within cooldown should NOT forward")
	}
	if !result2.CoolingDown {
		t.Error("second stop should indicate cooldown active")
	}
}

func TestHandleEvent_NotificationCooldown(t *testing.T) {
	s := New(DefaultConfig())
	s.InSession = true

	payload := &event.Payload{
		Event:     event.EventNotification,
		SessionID: "session-1",
	}

	result1 := s.HandleEvent(payload)
	if !result1.ShouldForward {
		t.Error("first notification should forward")
	}

	result2 := s.HandleEvent(payload)
	if result2.ShouldForward {
		t.Error("second notification within 5s cooldown should NOT forward")
	}
}

func TestHandleEvent_PermissionRequestCooldown(t *testing.T) {
	s := New(DefaultConfig())
	s.InSession = true

	payload := &event.Payload{
		Event:     event.EventPermissionRequest,
		SessionID: "session-1",
	}

	result1 := s.HandleEvent(payload)
	if !result1.ShouldForward {
		t.Error("first permission_request should forward")
	}

	result2 := s.HandleEvent(payload)
	if result2.ShouldForward {
		t.Error("second permission_request within 1s cooldown should NOT forward")
	}
}

func TestHandleEvent_CooldownExpired(t *testing.T) {
	cfg := DefaultConfig()
	cfg.CooldownPermReqSec = 0.001
	cfg.CooldownNotifSec = 0.001
	cfg.CooldownStopSec = 0.001
	s := New(cfg)
	s.InSession = true

	payload := &event.Payload{
		Event:     event.EventStop,
		SessionID: "session-1",
	}

	s.HandleEvent(payload)
	time.Sleep(2 * time.Millisecond)

	result := s.HandleEvent(payload)
	if !result.ShouldForward {
		t.Error("stop after cooldown expired should forward")
	}
}

func TestHandleEvent_DifferentSessions(t *testing.T) {
	s := New(DefaultConfig())
	s.InSession = true

	payload1 := &event.Payload{
		Event:     event.EventStop,
		SessionID: "session-1",
	}
	payload2 := &event.Payload{
		Event:     event.EventStop,
		SessionID: "session-2",
	}

	s.HandleEvent(payload1)
	result := s.HandleEvent(payload2)
	if !result.ShouldForward {
		t.Error("different session should have independent cooldown")
	}
}

func TestHandleEvent_NotificationWithoutSession(t *testing.T) {
	s := New(DefaultConfig())
	s.InSession = false

	payload := &event.Payload{
		Event:     event.EventNotification,
		SessionID: "session-1",
	}

	result := s.HandleEvent(payload)
	if result.ShouldForward {
		t.Error("notification should NOT forward when not in session")
	}
}

func TestHandleEvent_Working(t *testing.T) {
	s := New(DefaultConfig())

	payload := &event.Payload{
		Event:     event.EventWorking,
		SessionID: "session-1",
	}

	result := s.HandleEvent(payload)
	if !result.ShouldForward {
		t.Error("working should always forward")
	}
}

func TestHandleEvent_NoSessionIDAlwaysDisplays(t *testing.T) {
	s := New(DefaultConfig())
	s.InSession = true

	payload := &event.Payload{
		Event:     event.EventStop,
		SessionID: "",
	}

	result1 := s.HandleEvent(payload)
	if !result1.ShouldForward {
		t.Error("first stop without sessionID should forward")
	}

	result2 := s.HandleEvent(payload)
	if !result2.ShouldForward {
		t.Error("stop without sessionID should always display (no cooldown)")
	}
}

func TestHandleEvent_PermissionRequestNotInSession(t *testing.T) {
	s := New(DefaultConfig())
	s.InSession = false

	payload := &event.Payload{
		Event:     event.EventPermissionRequest,
		SessionID: "session-1",
	}

	result := s.HandleEvent(payload)
	if result.ShouldForward {
		t.Error("permission_request should NOT forward when not in session")
	}
}

func TestStatus(t *testing.T) {
	s := New(DefaultConfig())
	s.InSession = true
	s.CurrentSession = "session-1"
	s.LastEvent = "working"
	s.LastEventTime = time.Now()

	status := s.Status()
	if !status.InSession {
		t.Error("status should report in_session")
	}
	if status.SessionID != "session-1" {
		t.Errorf("expected session-1, got %s", status.SessionID)
	}
}

func TestSessionsList_MaxRecords(t *testing.T) {
	s := New(DefaultConfig())
	for i := 0; i < 60; i++ {
		s.recordSession("session", "stop", time.Now())
	}
	list := s.SessionsList()
	if len(list.RecentSessions) > 50 {
		t.Errorf("sessions list should be capped at 50, got %d", len(list.RecentSessions))
	}
}
