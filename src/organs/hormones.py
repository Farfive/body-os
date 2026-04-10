from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field

from src.nervous_system.signals import Signal, SignalType
from src.organs.base import Organ

logger = logging.getLogger("body_os.hormones")


@dataclass
class HormoneState:
    active: bool = False
    released_at: float = 0.0
    duration_s: float = 0.0
    level: float = 0.0  # 0.0 = none, 1.0 = max


class Hormones(Organ):
    """Endocrine system — global state modifiers.

    Hormones change the behavior of the ENTIRE organism with one signal.
    Unlike the nervous system (targeted, fast), hormones are
    slow, diffuse, and affect everything.

    Adrenaline: emergency mode — all resources to threat response
    Cortisol: sustained stress — degraded performance, warning to operator
    Dopamine: reward signal — successful task → reinforce pattern
    Melatonin: scheduled downtime — maintenance, memory consolidation
    """

    name = "hormones"
    vital = False

    def __init__(
        self,
        adrenaline_duration_s: float = 300.0,
        cortisol_duration_s: float = 600.0,
        dopamine_duration_s: float = 60.0,
    ) -> None:
        super().__init__()
        self._hormones: dict[str, HormoneState] = {
            "adrenaline": HormoneState(duration_s=adrenaline_duration_s),
            "cortisol": HormoneState(duration_s=cortisol_duration_s),
            "dopamine": HormoneState(duration_s=dopamine_duration_s),
            "melatonin": HormoneState(duration_s=3600.0),
        }
        self._releases = 0

    async def on_start(self) -> None:
        self._spawn(self._decay_loop())
        logger.info("Endocrine system online")

    async def handle_signal(self, signal: Signal) -> Signal | None:
        if signal.type == SignalType.HEARTBEAT:
            return await self.handle_heartbeat(signal)

        if signal.type == SignalType.ALARM:
            # Organ failure → release adrenaline + cortisol
            await self.release("adrenaline", level=0.8)
            await self.release("cortisol", level=0.5)
            return None

        if signal.type == SignalType.COMMAND:
            cmd = signal.payload.get("command")
            if cmd == "release":
                hormone = signal.payload.get("hormone", "")
                level = signal.payload.get("level", 1.0)
                await self.release(hormone, level=level)
                return signal.reply({"released": hormone, "level": level})
        return None

    async def release(self, hormone: str, level: float = 1.0) -> None:
        """Release a hormone into the organism."""
        state = self._hormones.get(hormone)
        if state is None:
            logger.warning(f"Unknown hormone: {hormone}")
            return

        state.active = True
        state.released_at = time.time()
        state.level = min(1.0, max(0.0, level))
        self._releases += 1

        logger.info(f"Hormone released: {hormone} (level={state.level:.1f})")

        # Push into bloodstream
        if self._blood:
            await self._blood.push(active_hormones=hormone)
            # Apply systemic effects
            if hormone == "adrenaline":
                await self._blood.push(stress_level=min(1.0, self._blood.get_context().stress_level + 0.3))
            elif hormone == "cortisol":
                await self._blood.push(stress_level=min(1.0, self._blood.get_context().stress_level + 0.2))
            elif hormone == "dopamine":
                await self._blood.push(stress_level=max(0.0, self._blood.get_context().stress_level - 0.1))

        if self._lymph:
            await self._lymph.drain_audit(
                "hormones", f"release:{hormone}",
                level=state.level,
            )

    async def on_immune_threat(self) -> None:
        """Called when immune system detects a threat."""
        await self.release("adrenaline", level=1.0)

    async def on_task_success(self) -> None:
        """Called when a task completes successfully."""
        await self.release("dopamine", level=0.6)

    async def on_high_latency(self) -> None:
        """Called when heart detects sustained high latency."""
        await self.release("cortisol", level=0.4)

    async def _decay_loop(self) -> None:
        """Hormones decay over time — levels drop back to 0."""
        while True:
            await asyncio.sleep(5.0)
            now = time.time()
            for name, state in self._hormones.items():
                if not state.active:
                    continue
                elapsed = now - state.released_at
                if elapsed >= state.duration_s:
                    state.active = False
                    state.level = 0.0
                    logger.info(f"Hormone decayed: {name}")
                    if self._blood:
                        await self._blood.remove_hormone(name)
                else:
                    # Linear decay
                    remaining = 1.0 - (elapsed / state.duration_s)
                    state.level *= remaining

    def get_mood(self) -> dict:
        """Current hormonal state as a human-readable mood."""
        active = {n: s for n, s in self._hormones.items() if s.active}
        if not active:
            return {"mood": "calm", "hormones": {}}

        mood = "calm"
        if "adrenaline" in active:
            mood = "alert"
        if "cortisol" in active:
            mood = "stressed" if mood == "calm" else "fight-or-flight"
        if "dopamine" in active:
            mood = "satisfied" if mood == "calm" else mood
        if "melatonin" in active:
            mood = "sleepy"

        return {
            "mood": mood,
            "hormones": {n: round(s.level, 2) for n, s in active.items()},
        }

    def get_vitals(self) -> dict:
        base = super().get_vitals()
        base.update({
            "releases": self._releases,
            **self.get_mood(),
        })
        return base
