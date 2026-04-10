from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger("body_os.lymphatic")


class DrainType(Enum):
    AUDIT = "audit"          # what happened, who did it
    FAILED_SIGNAL = "failed" # signals that failed delivery
    WASTE = "waste"          # stale context, expired cache
    SECURITY = "security"    # threat events, blocked attacks


@dataclass
class LymphPacket:
    """A packet of waste/audit data flowing through the lymphatic system."""
    drain_type: DrainType
    source: str
    payload: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    retries: int = 0
    max_retries: int = 3


class LymphNode:
    """A processing node in the lymphatic system.
    Like biological lymph nodes, these filter and process waste.
    """

    def __init__(self, name: str, drain_types: list[DrainType]) -> None:
        self.name = name
        self.drain_types = drain_types
        self.processed = 0

    async def process(self, packet: LymphPacket) -> bool:
        """Process a lymph packet. Return True if handled, False to pass on."""
        self.processed += 1
        return True


class AuditNode(LymphNode):
    """Logs all audit events to a persistent store."""

    def __init__(self, max_log_size: int = 10000) -> None:
        super().__init__("audit_node", [DrainType.AUDIT, DrainType.SECURITY])
        self._log: deque[dict] = deque(maxlen=max_log_size)

    async def process(self, packet: LymphPacket) -> bool:
        self._log.append({
            "type": packet.drain_type.value,
            "source": packet.source,
            "payload": packet.payload,
            "timestamp": packet.timestamp,
        })
        await super().process(packet)
        return True

    def get_log(self, last_n: int = 50) -> list[dict]:
        return list(self._log)[-last_n:]


class RetryNode(LymphNode):
    """Retries failed signals after a delay."""

    def __init__(self, retry_delay_s: float = 5.0) -> None:
        super().__init__("retry_node", [DrainType.FAILED_SIGNAL])
        self._retry_delay_s = retry_delay_s
        self._pending: deque[LymphPacket] = deque()
        self._dead_letters: deque[LymphPacket] = deque(maxlen=1000)

    async def process(self, packet: LymphPacket) -> bool:
        await super().process(packet)
        if packet.retries < packet.max_retries:
            packet.retries += 1
            self._pending.append(packet)
            logger.info(
                f"RetryNode: queued {packet.source} signal for retry "
                f"({packet.retries}/{packet.max_retries})"
            )
        else:
            self._dead_letters.append(packet)
            logger.warning(
                f"RetryNode: {packet.source} signal moved to dead letters "
                f"after {packet.max_retries} retries"
            )
        return True

    @property
    def dead_letter_count(self) -> int:
        return len(self._dead_letters)

    def get_dead_letters(self, last_n: int = 20) -> list[dict]:
        return [
            {"source": p.source, "payload": p.payload, "timestamp": p.timestamp}
            for p in list(self._dead_letters)[-last_n:]
        ]


class LymphaticSystem:
    """Background drain, audit trail, retry queue.

    Nervous system = fast, synchronous signals
    Circulatory = continuous shared context
    Lymphatic = slow, async background processing

    Collects waste from all organs, routes to lymph nodes for processing.
    """

    def __init__(self, drain_interval_s: float = 2.0) -> None:
        self._drain_interval_s = drain_interval_s
        self._queue: asyncio.Queue[LymphPacket] = asyncio.Queue()
        self._nodes: list[LymphNode] = []
        self._running = False
        self._task: asyncio.Task | None = None
        self._total_drained = 0

        # Default nodes
        self._audit_node = AuditNode()
        self._retry_node = RetryNode()
        self._nodes.append(self._audit_node)
        self._nodes.append(self._retry_node)

    async def start(self) -> None:
        self._running = True
        self._task = asyncio.create_task(self._drain_loop())
        logger.info(f"Lymphatic system online — draining every {self._drain_interval_s}s")

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        # Drain remaining
        while not self._queue.empty():
            packet = self._queue.get_nowait()
            await self._process_packet(packet)

    async def drain(self, packet: LymphPacket) -> None:
        """Push waste into the lymphatic system for background processing."""
        await self._queue.put(packet)

    async def drain_audit(self, source: str, event: str, **details: Any) -> None:
        """Convenience: log an audit event."""
        await self.drain(LymphPacket(
            drain_type=DrainType.AUDIT,
            source=source,
            payload={"event": event, **details},
        ))

    async def drain_failed(self, source: str, signal_data: dict) -> None:
        """Convenience: queue a failed signal for retry."""
        await self.drain(LymphPacket(
            drain_type=DrainType.FAILED_SIGNAL,
            source=source,
            payload=signal_data,
        ))

    async def drain_security(self, source: str, threat: str, **details: Any) -> None:
        """Convenience: log a security event."""
        await self.drain(LymphPacket(
            drain_type=DrainType.SECURITY,
            source=source,
            payload={"threat": threat, **details},
        ))

    async def _drain_loop(self) -> None:
        while self._running:
            try:
                packet = await asyncio.wait_for(
                    self._queue.get(), timeout=self._drain_interval_s
                )
                await self._process_packet(packet)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

    async def _process_packet(self, packet: LymphPacket) -> None:
        self._total_drained += 1
        for node in self._nodes:
            if packet.drain_type in node.drain_types:
                try:
                    handled = await node.process(packet)
                    if handled:
                        break
                except Exception:
                    logger.exception(f"Error in lymph node {node.name}")

    def get_audit_log(self, last_n: int = 50) -> list[dict]:
        return self._audit_node.get_log(last_n)

    def get_dead_letters(self, last_n: int = 20) -> list[dict]:
        return self._retry_node.get_dead_letters(last_n)

    def get_vitals(self) -> dict:
        return {
            "running": self._running,
            "total_drained": self._total_drained,
            "queue_depth": self._queue.qsize(),
            "dead_letters": self._retry_node.dead_letter_count,
            "nodes": {
                node.name: {"processed": node.processed}
                for node in self._nodes
            },
        }
