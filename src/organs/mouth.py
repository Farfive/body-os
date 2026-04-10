from __future__ import annotations

import logging

from src.nervous_system.signals import Signal, SignalType
from src.organs.base import Organ

logger = logging.getLogger("body_os.mouth")


class Mouth(Organ):
    """Output organ. All responses exit the organism through the mouth.
    Enforces output policy, can be muted during lockdown.
    """

    name = "mouth"
    vital = False

    def __init__(self) -> None:
        super().__init__()
        self._muted = False
        self._messages_spoken = 0
        self._last_output: str | None = None

    async def on_start(self) -> None:
        logger.info("Mouth ready")

    async def handle_signal(self, signal: Signal) -> Signal | None:
        if signal.type == SignalType.HEARTBEAT:
            return await self.handle_heartbeat(signal)

        if signal.type == SignalType.RESPONSE:
            return await self._speak(signal)

        if signal.type == SignalType.COMMAND:
            cmd = signal.payload.get("command")
            if cmd == "mute":
                self._muted = True
                logger.info("Mouth muted")
            elif cmd == "unmute":
                self._muted = False
                logger.info("Mouth unmuted")
            return None

        return None

    async def _speak(self, signal: Signal) -> Signal | None:
        text = signal.payload.get("output", "")
        if self._muted:
            logger.info(f"Mouth muted — suppressed: {text[:50]}...")
            return signal.reply({"spoken": False, "reason": "muted"})

        self._last_output = text
        self._messages_spoken += 1
        logger.info(f"Mouth speaks: {text[:100]}")
        return signal.reply({"spoken": True, "output": text})

    def get_vitals(self) -> dict:
        base = super().get_vitals()
        base.update({
            "muted": self._muted,
            "messages_spoken": self._messages_spoken,
        })
        return base
