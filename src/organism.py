from __future__ import annotations

import asyncio
import logging
import time

from src.circulatory.bloodstream import Bloodstream
from src.cortex.brain import Brain
from src.cortex.consciousness import Consciousness
from src.lymphatic.lymph import LymphaticSystem
from src.nervous_system.bus import MessageBus
from src.nervous_system.signals import Priority, Signal, SignalType
from src.organs.base import Organ, OrganStatus
from src.organs.hormones import Hormones
from src.organs.kidneys import Kidneys
from src.organs.liver import Liver
from src.organs.lungs import Lungs
from src.organs.skeleton import Skeleton

logger = logging.getLogger("body_os")


class Organism:
    """The living agent. Full biological architecture:

    Systems:
    - Nervous system (MessageBus): fast, synchronous, point-to-point signals
    - Circulatory system (Bloodstream): continuous shared context flow
    - Lymphatic system: slow background drain, audit, retry
    - Skeleton: infrastructure, process management, auto-restart

    Organs:
    - Brain: LLM reasoning
    - Heart: heartbeat, health monitoring
    - Lungs: rate limiting, circuit breaker
    - Liver: input detoxification, prompt injection filtering
    - Kidneys: context garbage collection
    - Mouth: output formatting
    - Hormones: global state modifiers
    - Skeleton: infrastructure

    Meta:
    - Consciousness: self-awareness from organ vitals
    """

    def __init__(self, name: str = "body-os") -> None:
        self.name = name
        self._bus = MessageBus()
        self._blood = Bloodstream()
        self._lymph = LymphaticSystem()
        self._organs: dict[str, Organ] = {}
        self._brain: Brain | None = None
        self._skeleton: Skeleton | None = None
        self._lungs: Lungs | None = None
        self._liver: Liver | None = None
        self._kidneys: Kidneys | None = None
        self._hormones: Hormones | None = None
        self._consciousness: Consciousness | None = None
        self._alive = False
        self._started_at: float | None = None

        self._bus.set_lymphatic(self._lymph)

    # -- assembly --

    def attach(self, organ: Organ) -> Organism:
        """Attach an organ to the organism. Returns self for chaining."""
        self._bus.register(organ)
        self._organs[organ.name] = organ
        organ.bind_systems(blood=self._blood, lymph=self._lymph)
        if isinstance(organ, Brain):
            self._brain = organ
        if isinstance(organ, Skeleton):
            self._skeleton = organ
            organ.bind_organism(self)
        if isinstance(organ, Lungs):
            self._lungs = organ
        if isinstance(organ, Liver):
            self._liver = organ
        if isinstance(organ, Kidneys):
            self._kidneys = organ
        if isinstance(organ, Hormones):
            self._hormones = organ
        logger.info(f"Attached organ: {organ.name}")
        return self

    # -- lifecycle --

    async def wake_up(self) -> None:
        """Boot the organism — start all systems, then all organs."""
        logger.info(f"Waking up organism: {self.name}")
        await self._bus.start()
        await self._lymph.start()
        for organ in self._organs.values():
            await organ.start()
        self._alive = True
        self._started_at = time.time()
        self._consciousness = Consciousness(self)
        await self._lymph.drain_audit("organism", "wake_up", organs=list(self._organs.keys()))
        await self._blood.push(current_task="idle", stress_level=0.0)
        logger.info(f"Organism {self.name} is alive — {len(self._organs)} organs online")

    async def sleep(self) -> None:
        """Graceful shutdown."""
        logger.info(f"Organism {self.name} going to sleep...")
        await self._lymph.drain_audit("organism", "sleep")
        for organ in reversed(list(self._organs.values())):
            await organ.stop()
        await self._lymph.stop()
        await self._bus.stop()
        self._alive = False
        logger.info(f"Organism {self.name} is asleep")

    # -- main API --

    async def process(self, user_input: str) -> str:
        """Send input through the full organism pipeline.

        Flow:
        1. Lungs: rate limit check (inhale)
        2. Liver: detoxify input (filter injections, PII)
        3. Blood: push context
        4. Brain: think (with consciousness context)
        5. Hormones: dopamine on success
        6. Blood: push response
        7. Lungs: report success (exhale)
        8. Mouth: speak
        """
        if not self._alive:
            raise RuntimeError("Organism is not alive — call wake_up() first")
        if self._brain is None:
            raise RuntimeError("No brain attached — cannot process input")

        # 1. LUNGS — can we breathe? (rate limiting)
        if self._lungs:
            allowed = await self._lungs.inhale()
            if not allowed:
                if self._hormones:
                    await self._hormones.on_high_latency()
                return "[rate limited — organism is holding its breath]"

        # 2. LIVER — detoxify input
        clean_input = user_input
        if self._liver:
            clean_input, report = await self._liver.detoxify(user_input)
            if report["blocked"]:
                if self._lungs:
                    await self._lungs.exhale(success=False)
                if self._hormones:
                    await self._hormones.on_immune_threat()
                return "[input blocked by liver — toxic content detected]"

        # 3. BLOOD — push input as context
        await self._blood.push(
            conversation_history={"role": "user", "content": clean_input},
            current_task="processing",
        )

        # 4. BRAIN — think, with consciousness self-awareness
        brain_input = clean_input
        if self._consciousness:
            self_prompt = self._consciousness.get_self_prompt()
            brain_input = f"{self_prompt}\n\nUser: {clean_input}"

        think_signal = Signal(
            type=SignalType.THINK,
            source="organism",
            target="brain",
            payload={"input": brain_input},
            priority=Priority.NORMAL,
        )

        decision = await self._bus.send_and_wait(think_signal)
        if decision is None:
            if self._lungs:
                await self._lungs.exhale(success=False)
            await self._lymph.drain_failed("organism", {"type": "think", "input": clean_input})
            return "[brain unresponsive]"

        output_text = decision.payload.get("output", "")

        # 5. HORMONES — reward on success
        if self._hormones:
            await self._hormones.on_task_success()

        # 6. BLOOD — push response
        await self._blood.push(
            conversation_history={"role": "assistant", "content": output_text},
            current_task="idle",
        )

        # 7. LUNGS — exhale (report success)
        if self._lungs:
            await self._lungs.exhale(success=True)

        # AUDIT via lymphatic
        await self._lymph.drain_audit(
            "organism", "process",
            input=user_input[:200],
            output=output_text[:200],
        )

        # 8. MOUTH — speak
        mouth = self._organs.get("mouth")
        if mouth:
            speak_signal = Signal(
                type=SignalType.RESPONSE,
                source="brain",
                target="mouth",
                payload={"output": output_text},
                priority=Priority.NORMAL,
            )
            result = await self._bus.send_and_wait(speak_signal)
            if result and result.payload.get("spoken"):
                return result.payload.get("output", output_text)

        return output_text

    # -- system access --

    @property
    def blood(self) -> Bloodstream:
        return self._blood

    @property
    def lymph(self) -> LymphaticSystem:
        return self._lymph

    @property
    def consciousness(self) -> Consciousness | None:
        return self._consciousness

    # -- vitals --

    def get_vitals(self, include_consciousness: bool = True) -> dict:
        uptime = time.time() - self._started_at if self._started_at else 0.0
        result = {
            "organism": self.name,
            "alive": self._alive,
            "uptime_s": round(uptime, 1),
            "systems": {
                "nervous": {"queue_depth": self._bus._queue.qsize()},
                "circulatory": self._blood.get_vitals(),
                "lymphatic": self._lymph.get_vitals(),
            },
            "organs": {
                name: organ.get_vitals() for name, organ in self._organs.items()
            },
        }
        if include_consciousness and self._consciousness:
            result["consciousness"] = self._consciousness.feel()
        return result

    @property
    def is_alive(self) -> bool:
        return self._alive
