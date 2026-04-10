from __future__ import annotations

import asyncio
import logging

from src.nervous_system.signals import Signal, SignalType
from src.organs.base import Organ

logger = logging.getLogger("body_os.kidneys")


class Kidneys(Organ):
    """Context garbage collection. Filters the bloodstream continuously.

    Removes stale conversation turns, prevents context poisoning.
    When blood pressure (context depth) gets too high → flush.
    Like real kidneys: you don't notice them until they fail,
    then everything gets toxic.
    """

    name = "kidneys"
    vital = False

    def __init__(
        self,
        context_max_turns: int = 100,
        flush_threshold: float = 0.8,
        cleanup_interval_s: float = 15.0,
    ) -> None:
        super().__init__()
        self._max_turns = context_max_turns
        self._flush_threshold = flush_threshold
        self._cleanup_interval_s = cleanup_interval_s
        self._flushes = 0
        self._turns_removed = 0

    async def on_start(self) -> None:
        self._spawn(self._cleanup_loop())
        logger.info(
            f"Kidneys online — max {self._max_turns} turns, "
            f"flush at {self._flush_threshold*100:.0f}% capacity"
        )

    async def handle_signal(self, signal: Signal) -> Signal | None:
        if signal.type == SignalType.HEARTBEAT:
            return await self.handle_heartbeat(signal)
        if signal.type == SignalType.COMMAND:
            if signal.payload.get("command") == "flush":
                removed = await self._flush()
                return signal.reply({"flushed": True, "turns_removed": removed})
        return None

    async def _cleanup_loop(self) -> None:
        while True:
            await asyncio.sleep(self._cleanup_interval_s)
            await self._check_and_clean()

    async def _check_and_clean(self) -> None:
        if self._blood is None:
            return

        ctx = self._blood.get_context()
        turns = len(ctx.conversation_history)
        capacity = turns / max(self._max_turns, 1)

        if capacity >= self._flush_threshold:
            logger.warning(
                f"Kidneys: context at {capacity*100:.0f}% capacity "
                f"({turns}/{self._max_turns} turns) — flushing"
            )
            removed = await self._flush()
            if self._lymph:
                await self._lymph.drain_audit(
                    "kidneys", "auto_flush",
                    turns_before=turns,
                    turns_removed=removed,
                    capacity=round(capacity, 2),
                )

    async def _flush(self) -> int:
        """Remove oldest conversation turns to bring context under threshold.

        Keeps the most recent turns (short-term memory) and
        removes older ones (they should already be in long-term memory).
        """
        if self._blood is None:
            return 0

        ctx = self._blood.get_context()
        turns = len(ctx.conversation_history)
        target = int(self._max_turns * 0.5)  # flush down to 50% capacity

        if turns <= target:
            return 0

        to_remove = turns - target
        # Keep the last N turns, drop the oldest
        trimmed = ctx.conversation_history[to_remove:]

        async with self._blood._lock:
            self._blood._context.conversation_history = trimmed

        self._flushes += 1
        self._turns_removed += to_remove

        # Update blood pressure reading
        waste_level = to_remove / max(turns, 1)
        logger.info(f"Kidneys flushed {to_remove} stale turns (waste level: {waste_level:.1%})")

        return to_remove

    def get_waste_level(self) -> float:
        """Current waste level: how full the context is relative to max."""
        if self._blood is None:
            return 0.0
        ctx = self._blood.get_context()
        return len(ctx.conversation_history) / max(self._max_turns, 1)

    def get_vitals(self) -> dict:
        base = super().get_vitals()
        base.update({
            "waste_level": round(self.get_waste_level(), 3),
            "max_turns": self._max_turns,
            "flushes": self._flushes,
            "total_turns_removed": self._turns_removed,
        })
        return base
