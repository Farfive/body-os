from __future__ import annotations

from src.nervous_system.signals import Signal


class ReflexArc:
    """Pre-programmed responses that skip the brain entirely.
    Phase 2 will add actual reflex rules — for now this is a stub.
    """

    def __init__(self) -> None:
        self._rules: list = []

    def check(self, signal: Signal) -> Signal | None:
        """Check if a signal triggers a reflex. Returns response or None."""
        return None
