package state

import (
	"sync"
	"time"

	"hook-mcp/internal/event"
)

type HookState struct {
	mu             sync.RWMutex
	cfg            Config
	agentReachable bool

	InSession      bool
	CurrentSession string
	LastEvent      string
	LastEventTime  time.Time
	LastStopByKey  map[string]time.Time
	Sessions       []SessionRecord
}

type Config struct {
	AgentHost          string
	AgentPort          int
	AgentTimeoutMs     int
	CooldownPermReqSec float64
	CooldownNotifSec   float64
	CooldownStopSec    float64
	CooldownDefaultSec float64
}

type SessionRecord struct {
	SessionID string    `json:"session_id"`
	LastEvent string    `json:"last_event"`
	LastTime  time.Time `json:"last_time"`
}

type StatusResponse struct {
	InSession      bool                       `json:"in_session"`
	SessionID      string                     `json:"session_id"`
	LastEvent      string                     `json:"last_event"`
	LastEventTime  string                     `json:"last_event_time"`
	Cooldowns      map[string]string          `json:"cooldowns"`
	AgentReachable bool                       `json:"agent_reachable"`
	RecentSessions []SessionRecord            `json:"recent_sessions,omitempty"`
}

type HandleResult struct {
	ShouldForward  bool
	CoolingDown    bool
	CooldownKey    string
	CooldownRemain float64
}

func DefaultConfig() Config {
	return Config{
		AgentHost:          "127.0.0.1",
		AgentPort:          47653,
		AgentTimeoutMs:     2000,
		CooldownPermReqSec: 1.0,
		CooldownNotifSec:   5.0,
		CooldownStopSec:    8.0,
		CooldownDefaultSec: 8.0,
	}
}

func New(cfg Config) *HookState {
	return &HookState{
		cfg:            cfg,
		agentReachable: true,
		InSession:      false,
		LastStopByKey:  make(map[string]time.Time),
		Sessions:       make([]SessionRecord, 0),
	}
}

func (s *HookState) Config() Config {
	return s.cfg
}

func (s *HookState) HandleEvent(payload *event.Payload) HandleResult {
	s.mu.Lock()
	defer s.mu.Unlock()

	eventName := payload.Event
	sessionID := payload.SessionID
	now := time.Now()

	s.LastEvent = eventName
	s.LastEventTime = now

	if sessionID != "" && sessionID != s.CurrentSession {
		s.CurrentSession = sessionID
		s.recordSession(sessionID, eventName, now)
	}

	switch eventName {
	case event.EventReset:
		s.InSession = true
		return HandleResult{ShouldForward: true}

	case event.EventWorking:
		return HandleResult{ShouldForward: true}

	case event.EventPermissionRequest:
		if !s.InSession {
			return HandleResult{ShouldForward: false}
		}
		if !s.shouldDisplay(payload) {
			key := s.cooldownKey(payload)
			last := s.LastStopByKey[key]
			return HandleResult{
				ShouldForward:  false,
				CoolingDown:    true,
				CooldownKey:    key,
				CooldownRemain: s.getCooldown(eventName) - now.Sub(last).Seconds(),
			}
		}
		s.updateCooldown(payload)
		return HandleResult{ShouldForward: true}

	case event.EventNotification:
		if !s.InSession {
			return HandleResult{ShouldForward: false}
		}
		if !s.shouldDisplay(payload) {
			key := s.cooldownKey(payload)
			last := s.LastStopByKey[key]
			return HandleResult{
				ShouldForward:  false,
				CoolingDown:    true,
				CooldownKey:    key,
				CooldownRemain: s.getCooldown(eventName) - now.Sub(last).Seconds(),
			}
		}
		s.updateCooldown(payload)
		return HandleResult{ShouldForward: true}

	case event.EventStop:
		s.InSession = false
		if !s.shouldDisplay(payload) {
			key := s.cooldownKey(payload)
			last := s.LastStopByKey[key]
			return HandleResult{
				ShouldForward:  false,
				CoolingDown:    true,
				CooldownKey:    key,
				CooldownRemain: s.getCooldown(eventName) - now.Sub(last).Seconds(),
			}
		}
		s.updateCooldown(payload)
		return HandleResult{ShouldForward: true}

	default:
		return HandleResult{ShouldForward: true}
	}
}

func (s *HookState) shouldDisplay(payload *event.Payload) bool {
	sessionID := payload.SessionID
	if sessionID == "" {
		return true
	}
	key := s.cooldownKey(payload)
	last, ok := s.LastStopByKey[key]
	if !ok {
		return true
	}
	cooldown := s.getCooldown(payload.Event)
	return time.Since(last).Seconds() >= cooldown
}

func (s *HookState) updateCooldown(payload *event.Payload) {
	key := s.cooldownKey(payload)
	s.LastStopByKey[key] = time.Now()
}

func (s *HookState) cooldownKey(payload *event.Payload) string {
	return payload.Event + ":" + payload.SessionID
}

func (s *HookState) getCooldown(eventName string) float64 {
	switch eventName {
	case event.EventPermissionRequest:
		return s.cfg.CooldownPermReqSec
	case event.EventNotification:
		return s.cfg.CooldownNotifSec
	case event.EventStop:
		return s.cfg.CooldownStopSec
	default:
		return s.cfg.CooldownDefaultSec
	}
}

func (s *HookState) recordSession(sessionID, eventName string, t time.Time) {
	rec := SessionRecord{
		SessionID: sessionID,
		LastEvent: eventName,
		LastTime:  t,
	}
	s.Sessions = append(s.Sessions, rec)
	if len(s.Sessions) > 50 {
		s.Sessions = s.Sessions[len(s.Sessions)-50:]
	}
}

func (s *HookState) Status() *StatusResponse {
	s.mu.RLock()
	defer s.mu.RUnlock()

	cooldowns := make(map[string]string)
	for k, v := range s.LastStopByKey {
		cooldowns[k] = v.Format(time.RFC3339)
	}

	resp := &StatusResponse{
		InSession:      s.InSession,
		SessionID:      s.CurrentSession,
		LastEvent:      s.LastEvent,
		Cooldowns:      cooldowns,
		AgentReachable: s.agentReachable,
	}

	if !s.LastEventTime.IsZero() {
		resp.LastEventTime = s.LastEventTime.Format(time.RFC3339)
	}

	return resp
}

func (s *HookState) SessionsList() *StatusResponse {
	s.mu.RLock()
	defer s.mu.RUnlock()

	resp := &StatusResponse{
		InSession:      s.InSession,
		SessionID:      s.CurrentSession,
		RecentSessions: s.Sessions,
	}
	return resp
}

func (s *HookState) SetAgentReachable(reachable bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.agentReachable = reachable
}
