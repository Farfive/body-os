from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from src.nervous_system.signals import Priority, Signal, SignalType

if TYPE_CHECKING:
    from src.lymphatic.lymph import LymphaticSystem
    from src.organs.base import Organ

logger = logging.getLogger("body_os.bus")


class MessageBus:
    """Central nervous system — routes signals between organs."""

    def __init__(self) -> None:
        self._organs: dict[str, Organ] = {}
        self._queue: asyncio.PriorityQueue[tuple[int, float, Signal]] = (
            asyncio.PriorityQueue()
        )
        self._running = False
        self._task: asyncio.Task | None = None
        self._lymph: LymphaticSystem | None = None

    def set_lymphatic(self, lymph: LymphaticSystem) -> None:
        self._lymph = lymph

    def register(self, organ: Organ) -> None:
        self._organs[organ.name] = organ
        organ.bind(self)

    async def start(self) -> None:
        self._running = True
        self._task = asyncio.create_task(self._process_loop())

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def send(self, signal: Signal) -> None:
        # Critical signals bypass queue entirely
        if signal.priority == Priority.CRITICAL:
            await self._deliver(signal)
            return
        # Priority queue: lower number = higher priority (invert enum value)
        sort_key = -signal.priority.value
        await self._queue.put((sort_key, signal.timestamp, signal))

    async def send_and_wait(self, signal: Signal, timeout: float = 30.0) -> Signal | None:
        """Send a signal and wait for the response (direct delivery, no queue)."""
        if signal.target and signal.target in self._organs:
            organ = self._organs[signal.target]
            try:
                result = await asyncio.wait_for(
                    organ.handle_signal(signal), timeout=timeout
                )
                organ._vitals.signals_processed += 1
                return result
            except asyncio.TimeoutError:
                logger.warning(f"Timeout waiting for {signal.target} to handle {signal.type}")
                organ._vitals.errors += 1
                return None
        return None

    async def _process_loop(self) -> None:
        while self._running:
            try:
                sort_key, ts, signal = await asyncio.wait_for(
                    self._queue.get(), timeout=0.1
                )
                await self._deliver(signal)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

    async def _deliver(self, signal: Signal) -> None:
        if signal.target:
            # Targeted delivery
            organ = self._organs.get(signal.target)
            if organ is None:
                logger.warning(f"Signal to unknown organ: {signal.target}")
                await self._drain_failed(signal, "unknown_organ")
                return
            try:
                await organ.handle_signal(signal)
                organ._vitals.signals_processed += 1
            except Exception:
                logger.exception(f"Error in {signal.target} handling {signal.type}")
                organ._vitals.errors += 1
                await self._drain_failed(signal, "handler_exception")
        else:
            # Broadcast to all organs
            for name, organ in self._organs.items():
                if name == signal.source:
                    continue  # don't echo back to sender
                try:
                    await organ.handle_signal(signal)
                    organ._vitals.signals_processed += 1
                except Exception:
                    logger.exception(f"Error in {name} handling broadcast {signal.type}")
                    organ._vitals.errors += 1

    async def _drain_failed(self, signal: Signal, reason: str) -> None:
        if self._lymph:
            await self._lymph.drain_failed(
                source=f"bus:{signal.source}",
                signal_data={
                    "type": signal.type.value,
                    "target": signal.target,
                    "reason": reason,
                },
            )

    @property
    def organ_names(self) -> list[str]:
        return list(self._organs.keys())
