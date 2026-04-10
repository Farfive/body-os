from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum


class SignalType(Enum):
    # External
    REQUEST = "request"
    RESPONSE = "response"

    # Internal organ-to-organ
    HEARTBEAT = "heartbeat"
    HEARTBEAT_ACK = "heartbeat_ack"
    ALARM = "alarm"
    COMMAND = "command"
    STATUS = "status"

    # Brain
    THINK = "think"
    DECISION = "decision"

    # System
    WAKE_UP = "wake_up"
    SLEEP = "sleep"
    SHUTDOWN = "shutdown"


class Priority(Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3  # bypasses queue, handled immediately


@dataclass
class Signal:
    type: SignalType
    source: str  # organ name that sent this
    target: str | None = None  # None = broadcast to all
    payload: dict = field(default_factory=dict)
    priority: Priority = Priority.NORMAL
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: float = field(default_factory=time.time)

    @property
    def is_broadcast(self) -> bool:
        return self.target is None

    def reply(self, payload: dict, signal_type: SignalType | None = None) -> Signal:
        return Signal(
            type=signal_type or SignalType.RESPONSE,
            source=self.target or "unknown",
            target=self.source,
            payload=payload,
            priority=self.priority,
        )
