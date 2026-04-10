from __future__ import annotations

import asyncio
import logging
import time

from src.nervous_system.signals import Priority, Signal, SignalType
from src.organs.base import Organ, OrganStatus

logger = logging.getLogger("body_os.heart")


class Heart(Organ):
    """Heartbeat daemon. Pings every organ at a fixed interval.
    Tracks latency, detects organ failure, triggers alarms.
    If the heart stops, the organism is dead.
    """

    name = "heart"
    vital = True

    def __init__(
        self,
        interval_ms: int = 5000,
        cardiac_arrest_threshold: int = 3,
    ) -> None:
        super().__init__()
        self._interval_s = interval_ms / 1000.0
        self._arrest_threshold = cardiac_arrest_threshold
        self._beat_count = 0
        self._organ_misses: dict[str, int] = {}  # organ -> consecutive missed beats
        self._organ_latencies: dict[str, float] = {}

    async def on_start(self) -> None:
        self._beat_count = 0
        self._spawn(self._heartbeat_loop())
        logger.info(f"Heart started — beating every {self._interval_s}s")

    async def handle_signal(self, signal: Signal) -> Signal | None:
        if signal.type == SignalType.HEARTBEAT:
            return await self.handle_heartbeat(signal)
        return None

    async def _heartbeat_loop(self) -> None:
        while True:
            await asyncio.sleep(self._interval_s)
            self._beat_count += 1
            await self._ping_all_organs()
            # Heart pumps blood — circulate context to all organs
            if self._blood:
                await self._blood.circulate()

    async def _ping_all_organs(self) -> None:
        if self._bus is None:
            return
        for organ_name in self._bus.organ_names:
            if organ_name == self.name:
                continue
            beat = Signal(
                type=SignalType.HEARTBEAT,
                source=self.name,
                target=organ_name,
                priority=Priority.HIGH,
                payload={"beat": self._beat_count},
            )
            t0 = time.time()
            response = await self._bus.send_and_wait(beat, timeout=self._interval_s)
            if response is None:
                misses = self._organ_misses.get(organ_name, 0) + 1
                self._organ_misses[organ_name] = misses
                logger.warning(f"Heartbeat: {organ_name} missed beat #{misses}")
                if misses >= self._arrest_threshold:
                    await self._trigger_alarm(organ_name, misses)
            else:
                self._organ_misses[organ_name] = 0
                self._organ_latencies[organ_name] = time.time() - t0

    async def _trigger_alarm(self, organ_name: str, misses: int) -> None:
        logger.error(f"ALARM: {organ_name} unresponsive after {misses} missed heartbeats")
        alarm = Signal(
            type=SignalType.ALARM,
            source=self.name,
            target="brain",
            priority=Priority.CRITICAL,
            payload={
                "organ": organ_name,
                "missed_beats": misses,
                "message": f"{organ_name} is unresponsive",
            },
        )
        await self.emit(alarm)
        # Drain alarm to lymphatic for audit trail
        if self._lymph:
            await self._lymph.drain_audit(
                "heart", "alarm",
                organ=organ_name, missed_beats=misses,
            )

    def get_vitals(self) -> dict:
        base = super().get_vitals()
        base.update({
            "beat_count": self._beat_count,
            "bpm": round(60.0 / self._interval_s, 1),
            "organ_latencies": {k: round(v * 1000, 1) for k, v in self._organ_latencies.items()},
            "organ_misses": dict(self._organ_misses),
        })
        return base
