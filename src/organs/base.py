from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

from src.nervous_system.signals import Signal, SignalType

if TYPE_CHECKING:
    from src.circulatory.bloodstream import Bloodstream
    from src.lymphatic.lymph import LymphaticSystem
    from src.nervous_system.bus import MessageBus


class OrganStatus(Enum):
    DORMANT = "dormant"
    ACTIVE = "active"
    STRESSED = "stressed"
    FAILING = "failing"
    DEAD = "dead"


@dataclass
class OrganVitals:
    status: OrganStatus = OrganStatus.DORMANT
    uptime_s: float = 0.0
    signals_processed: int = 0
    last_heartbeat_ack: float = 0.0
    errors: int = 0
    extra: dict = field(default_factory=dict)


class Organ(ABC):
    """Base class for all organs in the BodyOS organism."""

    name: str  # unique organ identifier, e.g. "heart", "brain"
    vital: bool = False  # if True, organism dies when this organ dies

    def __init__(self) -> None:
        self._bus: MessageBus | None = None
        self._blood: Bloodstream | None = None
        self._lymph: LymphaticSystem | None = None
        self._vitals = OrganVitals()
        self._started_at: float | None = None
        self._tasks: list[asyncio.Task] = []

    # -- lifecycle --

    async def start(self) -> None:
        self._started_at = time.time()
        self._vitals.status = OrganStatus.ACTIVE
        await self.on_start()

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        self._tasks.clear()
        self._vitals.status = OrganStatus.DORMANT
        await self.on_stop()

    @abstractmethod
    async def on_start(self) -> None:
        ...

    async def on_stop(self) -> None:
        pass

    # -- signals --

    @abstractmethod
    async def handle_signal(self, signal: Signal) -> Signal | None:
        """Process an incoming signal. Return a response signal or None."""
        ...

    async def emit(self, signal: Signal) -> None:
        if self._bus is None:
            raise RuntimeError(f"{self.name}: not connected to message bus")
        await self._bus.send(signal)

    # -- health --

    def get_vitals(self) -> dict:
        if self._started_at:
            self._vitals.uptime_s = time.time() - self._started_at
        return {
            "organ": self.name,
            "status": self._vitals.status.value,
            "uptime_s": round(self._vitals.uptime_s, 1),
            "signals_processed": self._vitals.signals_processed,
            "errors": self._vitals.errors,
            **self._vitals.extra,
        }

    async def handle_heartbeat(self, signal: Signal) -> Signal:
        self._vitals.last_heartbeat_ack = time.time()
        return signal.reply(
            {"status": self._vitals.status.value},
            signal_type=SignalType.HEARTBEAT_ACK,
        )

    # -- internal helpers --

    def _spawn(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self._tasks.append(task)
        return task

    def bind(self, bus: MessageBus) -> None:
        self._bus = bus

    def bind_systems(self, blood: Bloodstream, lymph: LymphaticSystem) -> None:
        self._blood = blood
        self._lymph = lymph
