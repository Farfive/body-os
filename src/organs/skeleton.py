from __future__ import annotations

import asyncio
import logging
import os
import resource
import time
from typing import TYPE_CHECKING

from src.nervous_system.signals import Signal, SignalType
from src.organs.base import Organ, OrganStatus

if TYPE_CHECKING:
    from src.organism import Organism

logger = logging.getLogger("body_os.skeleton")


class Skeleton(Organ):
    """Infrastructure and runtime. Holds everything together.

    Tracks organ health from an infrastructure perspective,
    can restart failed organs, reports resource usage,
    and spawns worker processes (bone marrow).
    """

    name = "skeleton"
    vital = True

    def __init__(self, monitor_interval_s: float = 10.0) -> None:
        super().__init__()
        self._monitor_interval_s = monitor_interval_s
        self._organism: Organism | None = None
        self._restarts: dict[str, int] = {}
        self._pid = os.getpid()

    def bind_organism(self, organism: Organism) -> None:
        self._organism = organism

    async def on_start(self) -> None:
        self._spawn(self._monitor_loop())
        logger.info(
            f"Skeleton online — PID {self._pid}, "
            f"monitoring every {self._monitor_interval_s}s"
        )

    async def handle_signal(self, signal: Signal) -> Signal | None:
        if signal.type == SignalType.HEARTBEAT:
            return await self.handle_heartbeat(signal)

        if signal.type == SignalType.ALARM:
            organ_name = signal.payload.get("organ")
            if organ_name:
                logger.warning(f"Skeleton received alarm for {organ_name} — attempting restart")
                restarted = await self._restart_organ(organ_name)
                return signal.reply({"restarted": restarted, "organ": organ_name})
            return None

        if signal.type == SignalType.COMMAND:
            cmd = signal.payload.get("command")
            if cmd == "get_structure":
                return signal.reply({"structure": self._get_structure()})
            if cmd == "restart" and signal.payload.get("organ"):
                ok = await self._restart_organ(signal.payload["organ"])
                return signal.reply({"restarted": ok})
        return None

    async def _restart_organ(self, organ_name: str) -> bool:
        if self._organism is None:
            return False
        organ = self._organism._organs.get(organ_name)
        if organ is None:
            logger.error(f"Cannot restart unknown organ: {organ_name}")
            return False
        try:
            await organ.stop()
            await organ.start()
            self._restarts[organ_name] = self._restarts.get(organ_name, 0) + 1
            logger.info(f"Skeleton restarted {organ_name} (total restarts: {self._restarts[organ_name]})")
            return True
        except Exception:
            logger.exception(f"Failed to restart {organ_name}")
            return False

    async def _monitor_loop(self) -> None:
        while True:
            await asyncio.sleep(self._monitor_interval_s)
            usage = self._get_resource_usage()
            logger.debug(f"Resource usage: {usage}")
            # Check for organs in FAILING state and auto-restart
            if self._organism:
                for name, organ in self._organism._organs.items():
                    if name == self.name:
                        continue
                    if organ._vitals.status == OrganStatus.FAILING:
                        logger.warning(f"Skeleton detected {name} FAILING — auto-restart")
                        await self._restart_organ(name)

    def _get_resource_usage(self) -> dict:
        ru = resource.getrusage(resource.RUSAGE_SELF)
        return {
            "pid": self._pid,
            "memory_mb": round(ru.ru_maxrss / (1024 * 1024), 1),
            "user_time_s": round(ru.ru_utime, 2),
            "system_time_s": round(ru.ru_stime, 2),
        }

    def _get_structure(self) -> dict:
        organs = {}
        if self._organism:
            for name, organ in self._organism._organs.items():
                organs[name] = {
                    "status": organ._vitals.status.value,
                    "vital": organ.vital,
                    "restarts": self._restarts.get(name, 0),
                }
        return {
            "pid": self._pid,
            "organs": organs,
            "resources": self._get_resource_usage(),
        }

    def get_vitals(self) -> dict:
        base = super().get_vitals()
        base.update({
            "pid": self._pid,
            "restarts": dict(self._restarts),
            "resources": self._get_resource_usage(),
        })
        return base
