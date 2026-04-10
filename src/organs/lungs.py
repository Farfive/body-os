from __future__ import annotations

import asyncio
import logging
import time
from collections import deque

from src.nervous_system.signals import Signal, SignalType
from src.organs.base import Organ

logger = logging.getLogger("body_os.lungs")


class Lungs(Organ):
    """Rate limiting and flow control. Breathing = throttling.

    Inhale = accept request (consume from budget).
    Exhale = flush response (release budget).
    Hold breath = circuit breaker (reject all requests).

    Regulates oxygen (compute budget) in the bloodstream.
    """

    name = "lungs"
    vital = False

    def __init__(
        self,
        max_requests_per_minute: int = 60,
        circuit_breaker_threshold: float = 0.5,
        circuit_breaker_cooldown_s: float = 30.0,
    ) -> None:
        super().__init__()
        self._max_rpm = max_requests_per_minute
        self._cb_threshold = circuit_breaker_threshold
        self._cb_cooldown_s = circuit_breaker_cooldown_s

        # Sliding window for rate limiting
        self._request_times: deque[float] = deque()

        # Circuit breaker state
        self._holding_breath = False
        self._held_since: float | None = None

        # Error tracking for circuit breaker
        self._recent_results: deque[bool] = deque(maxlen=20)  # True=ok, False=error

        # Stats
        self._inhales = 0
        self._exhales = 0
        self._rejected = 0

    async def on_start(self) -> None:
        self._spawn(self._breathing_loop())
        logger.info(
            f"Lungs online — max {self._max_rpm} req/min, "
            f"circuit breaker at {self._cb_threshold*100:.0f}% error rate"
        )

    async def handle_signal(self, signal: Signal) -> Signal | None:
        if signal.type == SignalType.HEARTBEAT:
            return await self.handle_heartbeat(signal)
        return None

    async def inhale(self) -> bool:
        """Try to accept a request. Returns False if rate limited or circuit broken."""
        # Circuit breaker check
        if self._holding_breath:
            elapsed = time.time() - (self._held_since or 0)
            if elapsed < self._cb_cooldown_s:
                self._rejected += 1
                logger.warning(f"Lungs holding breath — rejecting request ({elapsed:.0f}s/{self._cb_cooldown_s:.0f}s)")
                return False
            # Cooldown expired — try breathing again
            self._holding_breath = False
            self._held_since = None
            logger.info("Lungs resuming breathing after cooldown")

        # Rate limit check — sliding window
        now = time.time()
        window_start = now - 60.0
        while self._request_times and self._request_times[0] < window_start:
            self._request_times.popleft()

        if len(self._request_times) >= self._max_rpm:
            self._rejected += 1
            logger.warning(f"Lungs rate limited — {len(self._request_times)}/{self._max_rpm} in last 60s")
            return False

        self._request_times.append(now)
        self._inhales += 1

        # Update oxygen level in bloodstream
        if self._blood:
            o2 = 1.0 - (len(self._request_times) / self._max_rpm)
            await self._blood.push(oxygen_level=max(0.0, o2))

        return True

    async def exhale(self, success: bool) -> None:
        """Report outcome of a processed request."""
        self._exhales += 1
        self._recent_results.append(success)

        # Check if we need to hold breath (circuit breaker)
        if len(self._recent_results) >= 5:
            error_rate = 1.0 - (sum(self._recent_results) / len(self._recent_results))
            if error_rate >= self._cb_threshold and not self._holding_breath:
                self._holding_breath = True
                self._held_since = time.time()
                logger.error(
                    f"Lungs HOLDING BREATH — error rate {error_rate*100:.0f}% "
                    f"exceeds threshold {self._cb_threshold*100:.0f}%"
                )
                if self._blood:
                    await self._blood.push(oxygen_level=0.0)
                if self._lymph:
                    await self._lymph.drain_audit(
                        "lungs", "circuit_breaker",
                        error_rate=round(error_rate, 2),
                    )

    async def _breathing_loop(self) -> None:
        """Periodic cleanup of sliding window + oxygen update."""
        while True:
            await asyncio.sleep(5.0)
            now = time.time()
            window_start = now - 60.0
            while self._request_times and self._request_times[0] < window_start:
                self._request_times.popleft()

            if self._blood and not self._holding_breath:
                o2 = 1.0 - (len(self._request_times) / max(self._max_rpm, 1))
                await self._blood.push(oxygen_level=max(0.0, o2))

    def get_vitals(self) -> dict:
        base = super().get_vitals()
        error_rate = 0.0
        if self._recent_results:
            error_rate = 1.0 - (sum(self._recent_results) / len(self._recent_results))
        base.update({
            "breathing": not self._holding_breath,
            "requests_in_window": len(self._request_times),
            "max_rpm": self._max_rpm,
            "error_rate": round(error_rate, 3),
            "inhales": self._inhales,
            "exhales": self._exhales,
            "rejected": self._rejected,
        })
        return base
