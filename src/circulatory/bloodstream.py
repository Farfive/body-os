from __future__ import annotations

import asyncio
import copy
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable

logger = logging.getLogger("body_os.bloodstream")


@dataclass
class ContextPacket:
    """A packet of context flowing through the bloodstream.

    Unlike signals (discrete, point-to-point), context packets are
    continuous shared state that every organ can read from.
    Think of it as nutrients/oxygen carried by blood.
    """

    conversation_history: list[dict] = field(default_factory=list)
    active_hormones: list[str] = field(default_factory=list)
    current_task: str = ""
    stress_level: float = 0.0
    oxygen_level: float = 1.0  # compute budget remaining (0.0 = starving)
    custom: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


class Bloodstream:
    """Circulatory system — continuous shared context flow.

    Nervous system carries SIGNALS (fast, discrete, point-to-point).
    Bloodstream carries CONTEXT (continuous, shared, broadcast).

    Every organ can:
    - read the current context (get_context)
    - enrich it (push nutrients: add conversation turns, update stress)
    - subscribe to changes (on_change callbacks)

    Heart pumps the blood (triggers circulation ticks).
    Lungs regulate oxygen (compute budget).
    """

    def __init__(self) -> None:
        self._context = ContextPacket()
        self._lock = asyncio.Lock()
        self._subscribers: list[Callable[[ContextPacket], Any]] = []
        self._circulation_count = 0

    def get_context(self) -> ContextPacket:
        """Read current blood context (snapshot copy)."""
        return copy.deepcopy(self._context)

    async def push(self, **updates: Any) -> None:
        """Push nutrients into the bloodstream (update context fields)."""
        async with self._lock:
            for key, value in updates.items():
                if key == "conversation_history" and isinstance(value, dict):
                    # Append a single turn
                    self._context.conversation_history.append(value)
                elif key == "active_hormones" and isinstance(value, str):
                    if value not in self._context.active_hormones:
                        self._context.active_hormones.append(value)
                elif hasattr(self._context, key):
                    setattr(self._context, key, value)
                else:
                    self._context.custom[key] = value
            self._context.timestamp = time.time()
        await self._notify()

    async def remove_hormone(self, hormone: str) -> None:
        async with self._lock:
            if hormone in self._context.active_hormones:
                self._context.active_hormones.remove(hormone)

    async def circulate(self) -> None:
        """One circulation tick — heart calls this each beat.
        Notifies all subscribers of current context.
        """
        self._circulation_count += 1
        await self._notify()

    def subscribe(self, callback: Callable[[ContextPacket], Any]) -> None:
        """Register a callback that fires on every context change."""
        self._subscribers.append(callback)

    async def _notify(self) -> None:
        ctx = self.get_context()
        for cb in self._subscribers:
            try:
                result = cb(ctx)
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                logger.exception("Error in bloodstream subscriber")

    @property
    def pressure(self) -> float:
        """Blood pressure = conversation history depth. High = overloaded."""
        return len(self._context.conversation_history) / 100.0

    def get_vitals(self) -> dict:
        return {
            "circulations": self._circulation_count,
            "pressure": round(self.pressure, 3),
            "oxygen_level": self._context.oxygen_level,
            "stress_level": self._context.stress_level,
            "active_hormones": list(self._context.active_hormones),
            "context_turns": len(self._context.conversation_history),
        }
